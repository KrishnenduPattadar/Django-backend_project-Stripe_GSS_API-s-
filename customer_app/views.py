import random
import logging
from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

from django.conf import settings
from django.db import transaction, IntegrityError
from django.utils import timezone
from rest_framework import status
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.views import APIView

from admin_app.pagination import standard_response, paginate_data
from admin_app.utils import IsCustomerAuthenticated
from customer_app.models import Customer, CustomerOTP, STLFile, Material, Unit, Quote, MaterialPricing, CustomerAddress
from customer_app.serializer import SendOTPSerializer, CustomerSerializer, ResendOTPSerializer, STLFileUploadSerializer, \
    STLFileSerializer, UpdateQuoteSerializer, MaterialWithPricingSerializer, CustomerProfileSerializer
from customer_app.swagger_schema import resend_otp_schema, customer_otp_schema, stl_file_upload_schema, \
    get_stl_files, update_stl_quote, list_materials_units, cart_summary, get_customer_profile, \
    update_customer_profile, list_customer_address, create_customer_address, update_customer_address, \
    delete_customer_address
from customer_app.utils import send_otp_email, generate_customer_tokens, CustomerJWTAuthentication, try_compute_stl_metrics, classify_size_from_bbox

from rest_framework.permissions import AllowAny

from rest_framework.views import APIView
from rest_framework.response import Response

#krish gss rate cheking curiour
from customer_app.go_sweep_spot import get_rates, make_gss_contact_from_setting_origin, make_gss_contact_from_customer, make_gss_packages_from_items, make_gss_packages_from_size
from django.shortcuts import get_object_or_404
from customer_app.models import Order, OrderItem, Customer, CustomerAddress, STLFile, Quote
import stripe
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
#krish after pay slt upload to zoho workdrive
# Create your views here.

# Module-level logger
logger = logging.getLogger(__name__)


def get_country_code(country_name):
    """Lightweight ISO2 resolver with safe defaults; avoids external deps.
    Accepts common names; returns 'NZ' if not recognized or missing.
    """
    if not country_name:
        return "NZ"
    name = str(country_name).strip().lower()
    common = {
        "new zealand": "NZ",
        "nz": "NZ",
        "aotearoa": "NZ",
        "australia": "AU",
        "au": "AU",
        "united states": "US",
        "united states of america": "US",
        "usa": "US",
        "us": "US",
        "india": "IN",
        "in": "IN",
        "united kingdom": "GB",
        "uk": "GB",
        "great britain": "GB",
    }
    return common.get(name, "NZ")


class CustomerOTPView(APIView):
    """
    Combined API:
    - If only email provided: send OTP
    - If email + otp_code provided: verify OTP and return JWT tokens
    """

    @customer_otp_schema
    def post(self, request):
        serializer = SendOTPSerializer(data=request.data)
        if not serializer.is_valid():
            return standard_response("error.", errors=serializer.errors,
                                     status_code=status.HTTP_400_BAD_REQUEST)

        email = serializer.validated_data["email"]
        otp_code_input = request.data.get("otp")  # optional

        # Step 1: Get or create customer
        customer = None
        created = False

        try:
            customer = Customer.objects.get(email=email)
        except Customer.DoesNotExist:
            # Create new customer with generated code
            for _ in range(3):
                try:
                    with transaction.atomic():
                        code = Customer.generate_customer_code()
                        customer = Customer.objects.create(
                            customer_code=code,
                            name=None,
                            email=email,
                        )
                    created = True
                    break
                except IntegrityError:
                    continue
            if customer is None:
                return standard_response(
                    "Could not create customer at the moment. Please try again.",
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE
                )

        # Step 2: If no OTP provided, generate and send OTP
        if not otp_code_input:
            otp_code = str(random.randint(100000, 999999))
            expires_at = timezone.now() + timedelta(minutes=5)
            CustomerOTP.objects.create(customer=customer, otp_code=otp_code, expires_at=expires_at)
            print("otp_code", otp_code)
            send_otp_email(customer.email, otp_code, username=customer.name, template_name="send_otp.html")

            return standard_response(
                "Customer created and OTP sent." if created else "OTP sent successfully.",
                data={
                    "customer_id": str(customer.id),
                    "customer_code": customer.customer_code,
                    "email": customer.email,
                    "is_new_customer": created
                },
                status_code=status.HTTP_200_OK
            )

        # Step 3: If OTP is provided, verify it
        otp_obj = CustomerOTP.objects.filter(customer=customer).order_by("-created_at").first()
        if not otp_obj:
            return standard_response("No OTP found. Please request a new OTP.", status_code=status.HTTP_400_BAD_REQUEST)

        if timezone.now() > otp_obj.expires_at:
            return standard_response("OTP expired. Please request a new OTP.", status_code=status.HTTP_400_BAD_REQUEST)
        if otp_obj.otp_code != otp_code_input:
            return standard_response("Invalid OTP.", errors={"otp_code": "Incorrect OTP."},
                                     status_code=status.HTTP_400_BAD_REQUEST)

        otp_obj.is_verified = True
        otp_obj.save(update_fields=["is_verified"])

        # Step 4: Generate JWT tokens
        tokens = generate_customer_tokens(customer)

        return standard_response(
            "OTP verified successfully.",
            data={
                "customer": CustomerSerializer(customer).data,
                "access_token": tokens["access"],
                "refresh_token": tokens["refresh"],
            },
            status_code=status.HTTP_200_OK
        )


class ResendOTPView(APIView):
    @resend_otp_schema
    def post(self, request):
        serializer = ResendOTPSerializer(data=request.data)
        if not serializer.is_valid():
            return standard_response("error", errors=serializer.errors,
                                     status_code=status.HTTP_400_BAD_REQUEST)

        email = serializer.validated_data["email"]

        try:
            customer = Customer.objects.get(email=email)
        except Customer.DoesNotExist:
            # If you want to auto-create here too, copy the create block from SendOTPView
            return standard_response("Customer not found. Please send OTP first.",
                                     status_code=status.HTTP_404_NOT_FOUND)

        # Generate a fresh OTP (latest one is always validated)
        resend_otp = SendOTPSerializer().create_otp(customer)
        send_otp_email(customer.email, resend_otp, username=customer.name, template_name="resend_otp.html")
        return standard_response(
            "OTP resent successfully.",
            data={"email": customer.email, "customer_code": customer.customer_code},
            status_code=status.HTTP_200_OK
        )


class STLFileUploadView(APIView):
    authentication_classes = [CustomerJWTAuthentication]
    permission_classes = [IsCustomerAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    @stl_file_upload_schema
    def post(self, request):
        customer = request.user

        files = request.FILES.getlist("files")
        if not files:
            return standard_response("No files uploaded.", status_code=400)
        if len(files) > 10:
            return standard_response("Maximum 10 files allowed per upload.", status_code=400)

        uploaded_files = []
        errors = []

        batch_id = uuid4()

        for f in files:
            serializer = STLFileUploadSerializer(
                data={"file": f},
                context={"customer": customer, "upload_batch_id": batch_id}
            )
            if serializer.is_valid():
                stl_file = serializer.save()
                # compute geometry metrics best-effort
                metrics = try_compute_stl_metrics(stl_file.file)
                if metrics:
                    from django.db.models import F
                    try:
                        stl_file.volume_cm3 = metrics["volume_cm3"]
                        stl_file.bbox_x_mm = metrics["bbox_x_mm"]
                        stl_file.bbox_y_mm = metrics["bbox_y_mm"]
                        stl_file.bbox_z_mm = metrics["bbox_z_mm"]
                        stl_file.size_code = classify_size_from_bbox(metrics["bbox_x_mm"], metrics["bbox_y_mm"], metrics["bbox_z_mm"]) 
                        stl_file.save(update_fields=["volume_cm3","bbox_x_mm","bbox_y_mm","bbox_z_mm","size_code"]) 
                    except Exception:
                        logger.exception("Failed to persist STL metrics for %s", stl_file.id)
                uploaded_files.append({
                    "id": str(stl_file.id),
                    "file_name": stl_file.file_name,
                    "file_size": STLFileUploadSerializer().get_file_size_format(stl_file)
                })
            else:
                errors.append({f.name: serializer.errors})

        if errors:
            return standard_response(
                "Some files failed validation.",
                data={"uploaded": uploaded_files, "errors": errors},
                status_code=400
            )

        return standard_response(
            "Files uploaded successfully.",
            data={
                "upload_batch_id": str(batch_id),
                "uploaded_files": uploaded_files
            }
        )


class STLFileDeleteAPIView(APIView):
    authentication_classes = [CustomerJWTAuthentication]
    permission_classes = [IsCustomerAuthenticated]

    def delete(self, request, pk):
        customer = request.user
        try:
            stl_file = STLFile.objects.get(id=pk, customer=customer)
            stl_file.file.delete(save=False)  # delete from storage
            stl_file.delete()  # delete from DB
            return standard_response(
                message="File deleted successfully.",
                data=None,
                status_code=status.HTTP_200_OK,
            )
        except STLFile.DoesNotExist:
            return standard_response(
                message="File not found.",
                data=None,
                status_code=status.HTTP_404_NOT_FOUND,
            )


class STLFileListAPIView(APIView):
    authentication_classes = [CustomerJWTAuthentication]
    permission_classes = [IsCustomerAuthenticated]

    @get_stl_files
    def get(self, request):
        customer = request.user

        # Get latest batch_id
        latest_batch_id = (
            STLFile.objects.filter(customer=customer)
            .order_by("-uploaded_at")
            .values_list("upload_batch_id", flat=True)
            .first()
        )

        if not latest_batch_id:
            return standard_response(
                message="No STL files found",
                data={"stl_files": [], "order_summary": {}},
                status_code=status.HTTP_200_OK,
            )

        # Fetch only STL files from the latest batch
        stl_files = STLFile.objects.filter(
            customer=customer, upload_batch_id=latest_batch_id
        ).order_by("-uploaded_at")

        # Get default material & prefer 'cm3' unit for volume-based pricing
        default_material = Material.objects.first()
        print("default_material", default_material)
        default_unit = Unit.objects.filter(name__iexact="cm3").first() or Unit.objects.first()
        print("default_unit", default_unit)

        # Get price from MaterialPricing
        default_material_price = Decimal("20.00") # add  default "unit_price": "20.00",
        if default_material and default_unit:
            pricing = MaterialPricing.objects.filter(
                material=default_material,
                unit=default_unit,
                status="Active"
            ).first()
            print("pricing", pricing)
            if pricing:
                default_material_price = Decimal(str(pricing.cost))
                print("default_material_price", default_material_price)

        # Ensure each STL file has a Quote; create if none exists using formula
        for stl in stl_files:
            if not hasattr(stl, "quote") or not stl.quote:
                quantity = 1
                material_rate = Decimal(default_material_price)
                # compute volume-based unit price if metrics available
                if stl.volume_cm3:
                    unit_price = (Decimal(stl.volume_cm3) * material_rate)
                else:
                    unit_price = material_rate
                total_price = unit_price * quantity

                quote = Quote.objects.create(
                    stl_file=stl,
                    customer=customer,
                    material=default_material,
                    unit=default_unit,
                    quantity=quantity,
                    unit_price=unit_price,
                    total_price=total_price,
                )
                stl.quote = quote

                # Serialize STL files
        stl_serializer = STLFileSerializer(stl_files, many=True)

        # Build order summary (add shipping and markup when known in cart view)
        total_items = stl_files.count()
        total_quantity = sum(f.quote.quantity for f in stl_files if f.quote)
        grand_total = sum(f.quote.total_price for f in stl_files if f.quote)

        order_summary = {
            "total_items": total_items,
            "total_quantity": total_quantity,
            "grand_total": grand_total,
        }

        # Final response
        return standard_response(
            message="STL files retrieved successfully",
            data={
                "stl_files": stl_serializer.data,
                "order_summary": order_summary,
            },
            status_code=status.HTTP_200_OK,
        )


class STLQuoteUpdateAPIView(APIView):
    authentication_classes = [CustomerJWTAuthentication]
    permission_classes = [IsCustomerAuthenticated]

    @update_stl_quote
    def patch(self, request, stl_file_id):
        serializer = UpdateQuoteSerializer(data=request.data, partial=True)
        if not serializer.is_valid():
            return standard_response(
                "error",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST
            )

        data = serializer.validated_data

        # Require at least one field to update
        if not any(k in data for k in ("material_id", "unit_id", "quantity")):
            return standard_response(
                "No fields to update. Provide quantity, material_id, or unit_id.",
                status_code=status.HTTP_400_BAD_REQUEST
            )

        # Fetch STL file
        try:
            stl_file = STLFile.objects.get(id=stl_file_id, customer=request.user)
        except STLFile.DoesNotExist:
            return standard_response("STL file not found.", status_code=status.HTTP_404_NOT_FOUND)

        # Fetch existing quote
        try:
            quote = Quote.objects.get(stl_file=stl_file)
        except Quote.DoesNotExist:
            return standard_response("Quote does not exist for this STL file.", status_code=status.HTTP_404_NOT_FOUND)

        # Determine new values or keep existing
        material = Material.objects.get(id=data["material_id"]) if "material_id" in data else quote.material
        unit = Unit.objects.get(id=data["unit_id"]) if "unit_id" in data else quote.unit
        quantity = data.get("quantity", quote.quantity)

        # Validate presence when pricing lookup is required
        if material is None or unit is None:
            return standard_response(
                "material_id and unit_id are required to compute pricing.",
                status_code=status.HTTP_400_BAD_REQUEST
            )

        # Fetch pricing dynamically
        material_pricing = MaterialPricing.objects.filter(
            material=material,
            unit=unit,
            status="Active"
        ).first()

        if not material_pricing:
            return standard_response("No active pricing found for selected material and unit.", status_code=status.HTTP_400_BAD_REQUEST)

        unit_price = Decimal(material_pricing.cost)
        total_price = unit_price * quantity

        # Update the quote
        quote.material = material
        quote.unit = unit
        quote.quantity = quantity
        quote.unit_price = unit_price
        quote.total_price = total_price
        quote.save(update_fields=["material", "unit", "quantity", "unit_price", "total_price"])

        return standard_response(
            "Quote updated successfully.",
            data={
                "stl_file_id": str(stl_file.id),
                "material_id": str(material.id),
                "material_code": material.material_id,
                "material_name": material.name,
                "unit_id": str(unit.id),
                "unit_name": unit.name,
                "quantity": quantity,
                "unit_price": str(unit_price),
                "total_price": str(total_price)
            },
            status_code=status.HTTP_200_OK
        )


class MaterialWithPricingAPIView(APIView):
    authentication_classes = [CustomerJWTAuthentication]
    permission_classes = [IsCustomerAuthenticated]

    @list_materials_units
    def get(self, request):
        # fetch materials + related pricing & unit
        materials = Material.objects.prefetch_related("pricing__unit").all()
        serializer = MaterialWithPricingSerializer(materials, many=True)

        # apply your custom pagination
        paginated_data = paginate_data(request, serializer.data, default_page_size="all")

        return standard_response(
            message="Materials with pricing fetched successfully",
            data=paginated_data,
            status_code=status.HTTP_200_OK,
        )


class CartSummaryAPIView(APIView):
    authentication_classes = [CustomerJWTAuthentication]
    permission_classes = [IsCustomerAuthenticated]

    @cart_summary
    def get(self, request):
        customer = request.user

        latest_batch_id = (
            STLFile.objects.filter(customer=customer)
            .order_by("-uploaded_at")
            .values_list("upload_batch_id", flat=True)
            .first()
        )

        if not latest_batch_id:
            return standard_response(
                message="No STL files found",
                data={"stl_files": [], "order_summary": {}},
                status_code=status.HTTP_200_OK,
            )

        stl_files = STLFile.objects.filter(
            customer=customer, upload_batch_id=latest_batch_id
        ).order_by("-uploaded_at")

        stl_serializer = STLFileSerializer(stl_files, many=True)

        subtotal = Decimal("0.00")
        for f in stl_files:
            quote = getattr(f, "quote", None)
            if quote and getattr(quote, "total_price", None) is not None:
                subtotal += Decimal(str(quote.total_price))
        # Estimate shipping based on largest item's size_code; S/M/L flat rates
        size_order = {"S": 1, "M": 2, "L": 3}
        largest_size = None
        for f in stl_files:
            code = getattr(f, "size_code", None)
            if code and (largest_size is None or size_order.get(code, 0) > size_order.get(largest_size, 0)):
                largest_size = code
        if largest_size == "S":
            shipping_price = Decimal("8.00")
        elif largest_size == "M":
            shipping_price = Decimal("12.00")
        elif largest_size == "L":
            shipping_price = Decimal("1 .00")
        else:
            shipping_price = Decimal("0.00")
        # Ensure tax is computed with Decimals only
        raw_tax = getattr(settings, "TAX_RATE", 10)  # e.g., 10 for 10%
        tax_rate = (Decimal(str(raw_tax)) / Decimal("100"))

        tax_amount = subtotal * tax_rate
        # Apply markup and minimum order
        markup_rate = Decimal("0.10")  # 10% markup; adjust as needed
        markup_amount = subtotal * markup_rate
        pre_min_total = subtotal + shipping_price + tax_amount + markup_amount
        grand_total = pre_min_total if pre_min_total >= Decimal("20.00") else Decimal("20.00")

        total_quantity = 0
        for f in stl_files:
            quote = getattr(f, "quote", None)
            if quote and getattr(quote, "quantity", None) is not None:
                total_quantity += int(quote.quantity)

        order_summary = {
            "total_items": stl_files.count(),
            "total_quantity": total_quantity,
            "subtotal": f"{subtotal:.2f}",
            "shipping_price": f"{shipping_price:.2f}",
            "markup": f"{markup_amount:.2f}",
            "tax_amount": f"{tax_amount:.2f}",
            "grand_total": f"{grand_total:.2f}",
        }

        return standard_response(
            message="Cart summary retrieved successfully",
            data={
                "stl_files": stl_serializer.data,
                "order_summary": order_summary,
            },
        )


class CustomerProfileAPIView(APIView):
    authentication_classes = [CustomerJWTAuthentication]
    permission_classes = [IsCustomerAuthenticated]

    @get_customer_profile
    def get(self, request):
        customer = request.user
        addresses = customer.addresses.all()

        data = {
            "name": customer.name,
            "phone": customer.phone,
            "alternate_phone": customer.alternate_phone,
            "email": customer.email,  # read-only
            "addresses": CustomerProfileSerializer(addresses, many=True).data
        }
        return standard_response(message="Profile data", data=data)


class CustomerProfileUpdateAPIView(APIView):
    authentication_classes = [CustomerJWTAuthentication]
    permission_classes = [IsCustomerAuthenticated]

    @update_customer_profile
    def patch(self, request):
        customer = request.user
        data = request.data

        # Update profile fields
        customer.name = data.get("name", customer.name)
        customer.phone = data.get("phone", customer.phone)
        customer.alternate_phone = data.get("alternate_phone", customer.alternate_phone)
        customer.save()

        # Update/create addresses
        addresses_data = data.get("addresses", [])
        for addr_item in addresses_data:
            addr_id = addr_item.get("id")
            is_default = addr_item.get("is_default", False)

            # Get country id from dict or string
            country_data = addr_item.get("country")
            if isinstance(country_data, dict):
                country_id = country_data.get("id")
            else:
                country_id = country_data

            if addr_id:
                # Update existing address by id
                addr = CustomerAddress.objects.filter(id=addr_id, customer=customer).first()
                if addr:
                    addr.address_line1 = addr_item.get("address_line1", addr.address_line1)
                    addr.address_line2 = addr_item.get("address_line2", addr.address_line2)
                    addr.city = addr_item.get("city", addr.city)
                    addr.state = addr_item.get("state", addr.state)
                    addr.postal_code = addr_item.get("postal_code", addr.postal_code)
                    addr.country_id = country_id
                    addr.is_default = is_default
                    addr.save()
            else:
                # Find existing address by exact details
                addr = CustomerAddress.objects.filter(
                    customer=customer,
                    address_line1=addr_item.get("address_line1"),
                    address_line2=addr_item.get("address_line2"),
                    city=addr_item.get("city"),
                    state=addr_item.get("state"),
                    postal_code=addr_item.get("postal_code"),
                    country_id=country_id
                ).first()

                if addr:
                    # Update existing address if any other field changed (e.g., is_default)
                    addr.is_default = is_default
                    addr.save()
                else:
                    # Create new address
                    addr = CustomerAddress.objects.create(
                        customer=customer,
                        address_line1=addr_item.get("address_line1"),
                        address_line2=addr_item.get("address_line2"),
                        city=addr_item.get("city"),
                        state=addr_item.get("state"),
                        postal_code=addr_item.get("postal_code"),
                        country_id=country_id,
                        is_default=is_default
                    )

            # Handle default address
            if is_default:
                CustomerAddress.objects.filter(customer=customer).exclude(id=addr.id).update(is_default=False)

        return standard_response(message="Profile updated successfully")


class CustomerAddressListCreateAPIView(APIView):
    authentication_classes = [CustomerJWTAuthentication]
    permission_classes = [IsCustomerAuthenticated]

    @list_customer_address
    def get(self, request):
        addresses = CustomerAddress.objects.filter(customer=request.user)
        serializer = CustomerProfileSerializer(addresses, many=True)
        return standard_response(
            "Addresses retrieved successfully",
            data=serializer.data
        )

    @create_customer_address
    def post(self, request):
        serializer = CustomerProfileSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(customer=request.user)
            return standard_response(
                "Address added successfully",
                data=serializer.data,
                status_code=status.HTTP_201_CREATED
            )
        return standard_response(
            "Invalid address data",
            errors=serializer.errors,
            status_code=status.HTTP_400_BAD_REQUEST
        )


class CustomerAddressDetailAPIView(APIView):
    authentication_classes = [CustomerJWTAuthentication]
    permission_classes = [IsCustomerAuthenticated]

    @update_customer_address
    def patch(self, request, address_id):
        try:
            address = CustomerAddress.objects.get(id=address_id, customer=request.user)
        except CustomerAddress.DoesNotExist:
            return standard_response(
                "Address not found",
                status_code=status.HTTP_404_NOT_FOUND
            )

        serializer = CustomerProfileSerializer(address, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save(customer=request.user)  # enforce ownership
            return standard_response(
                "Address updated successfully",
                data=serializer.data,
                status_code=status.HTTP_200_OK
            )
        return standard_response(
            "Invalid address data",
            errors=serializer.errors,
            status_code=status.HTTP_400_BAD_REQUEST
        )

    @delete_customer_address
    def delete(self, request, address_id):
        try:
            address = CustomerAddress.objects.get(id=address_id, customer=request.user)
        except CustomerAddress.DoesNotExist:
            return standard_response(
                "Address not found",
                status_code=status.HTTP_404_NOT_FOUND
            )

        address.delete()
        return standard_response(
            "Address deleted successfully",
            status_code=status.HTTP_200_OK
        )



class GSSRatesTestView(APIView):  # GSS rates test endpoint

    authentication_classes = []   # disable authentication
    permission_classes = [AllowAny]  # allow public access

    def post(self, request):
        body = request.data

        gss = body.get("gss") or body

        # Case 1: Accept top-level GSS payload (Origin optional as per GSS docs)
        if gss.get("Destination") and gss.get("Packages"):
            origin = gss.get("Origin")        # optional
            destination = gss["Destination"]
            packages = gss["Packages"]

        else:
            # Case 2: Build from simplified structure (customer + items)
            customer_data = body.get("customer") or {}

            # Build contacts
            origin = make_gss_contact_from_setting_origin()
            destination = make_gss_contact_from_customer(customer_data)

            # Build packages
            items = body.get("items") or []
            item_dicts = [
                {
                    "volume_cm3": it.get("volume_cm3", 0),
                    "material": it.get("material", "")
                }
                for it in items
            ]
            packages = make_gss_packages_from_items(item_dicts)

        # Fetch GSS rates
        rates = get_rates(origin, destination, packages, delivery_ref="TEST-RATE-123")
        return Response(rates)

#krish for customer_id based gss rate checking
class GSSRatesByCustomerView(APIView):
    def post(self, request):
        customer_id = request.data.get("customer_id")
        packages = request.data.get("packages", [])
        address_id = request.data.get("address_id")  # let frontend pass chosen address

        if not customer_id or not packages:
            return Response({"error": "customer_id and packages are required"}, status=400)

        # Get customer
        try:
            customer = Customer.objects.get(id=customer_id)
        except Customer.DoesNotExist:
            return Response({"error": "Customer not found"}, status=404)

        # Get all addresses for this customer
        addresses = CustomerAddress.objects.filter(customer=customer)
        if not addresses.exists():
            return Response({"error": "Customer has no saved addresses"}, status=404)

        # If address_id is provided, use that one, else send list
        if address_id:
            try:
                address = addresses.get(id=address_id)
            except CustomerAddress.DoesNotExist:
                return Response({"error": "Address not found for this customer"}, status=404)

            # Build contacts
            origin = make_gss_contact_from_setting_origin()
            destination = {
                "Id": 0,
                "Name": customer.name,
                "Address": {
                    "BuildingName": "",
                    "StreetAddress": address.address_line1,
                    "Suburb": address.address_line2 or "",
                    "City": address.city,
                    "PostCode": address.postal_code,
                    "CountryCode": get_country_code(str(address.country) or "New Zealand"),
                },
                "ContactPerson": customer.name,
                "PhoneNumber": customer.phone,
                "Email": customer.email,
            }

            # Call GSS API
            rates = get_rates(origin, destination, packages, delivery_ref=f"RATE-{customer_id}")
            return Response(rates)

        # If no address_id provided → return list of all addresses so frontend can choose
        address_list = [
            {
                "id": str(addr.id),
                "address_line1": addr.address_line1,
                "address_line2": addr.address_line2,
                "city": addr.city,
                "state": addr.state,
                "postal_code": addr.postal_code,
                "country": addr.country.name if addr.country else "",
            }
            for addr in addresses
        ]
        return Response({"addresses": address_list})


#krish gss rate cheking curiour base in address id

class GSSRatesByAddressView(APIView):
    def post(self, request):
        address_id = request.data.get("address_id")
        size = request.data.get("size")  # optional: "S" | "M" | "L"
        packages = request.data.get("packages", [])

        if not address_id:
            return Response({"error": "address_id required"}, status=400)

        # fetch address
        addr = get_object_or_404(CustomerAddress, id=address_id)

        # build destination_contact
        destination_contact = {
            "Id": 0,
            "Name": addr.customer.name,
            "Address": {
                "BuildingName": "",
                "StreetAddress": addr.address_line1,
                "Suburb": addr.address_line2 or "",
                "City": addr.city,
                "PostCode": addr.postal_code or "",
                "CountryCode": get_country_code(addr.country.name) if addr.country else "NZ",
            },
            "ContactPerson": addr.customer.name,
            "PhoneNumber": addr.customer.phone or "",
            "Email": addr.customer.email or "",
        }
        print("DEBUG CUSTOMER FIELDS:", addr.customer)

        origin_contact = make_gss_contact_from_setting_origin()

        # If explicit packages not provided, infer from size or latest batch
        if not packages:
            if size:
                packages = make_gss_packages_from_size(size)
                if not packages:
                    return Response({"error": "Invalid size. Use S, M or L."}, status=400)
            else:
                # Auto infer: use largest size_code from customer's latest batch
                try:
                    latest_batch_id = (
                        STLFile.objects.filter(customer=addr.customer)
                        .order_by("-uploaded_at")
                        .values_list("upload_batch_id", flat=True)
                        .first()
                    )
                    size_order = {"S": 1, "M": 2, "L": 3}
                    inferred = None
                    if latest_batch_id:
                        qs = STLFile.objects.filter(customer=addr.customer, upload_batch_id=latest_batch_id)
                        for f in qs:
                            code = getattr(f, "size_code", None)
                            if code and (inferred is None or size_order.get(code, 0) > size_order.get(inferred, 0)):
                                inferred = code
                    if inferred:
                        packages = make_gss_packages_from_size(inferred)
                    else:
                        return Response({"error": "Size not provided and no auto size available. Provide size or packages."}, status=400)
                except Exception:
                    return Response({"error": "Failed to infer size. Provide size or packages."}, status=400)

        # call GSS API
        rates = get_rates(origin_contact, destination_contact, packages)

        return Response(rates, status=status.HTTP_200_OK)

        
from decimal import Decimal

class CreateOrderView(APIView):
    def post(self, request):
        data = request.data
        try:
            customer = Customer.objects.get(id=data["customer_id"])
            address = CustomerAddress.objects.get(id=data["address_id"], customer=customer)

            upload_batch_id = data.get("upload_batch_id")
            if not upload_batch_id:
                return Response({"error": "upload_batch_id is required"}, status=status.HTTP_400_BAD_REQUEST)

            batch_files = (
                STLFile.objects
                .filter(customer=customer, upload_batch_id=upload_batch_id)
                .order_by("uploaded_at")
            )
            if not batch_files.exists():
                return Response({"error": "No STL files found for this upload_batch_id"}, status=status.HTTP_404_NOT_FOUND)

            carrier = data["carrier"]

            # If skipping validation, just trust frontend:
            shipping_cost = Decimal(str(carrier.get("Cost")))

            # Create order with zeroed totals initially; we'll compute from items
            order = Order.objects.create(
                customer=customer,
                shipping_address=address,
                shipping_price=shipping_cost,
                subtotal=Decimal("0.00"),
                total_price=Decimal("0.00"),
            )

            # Create items for all files in the batch
            subtotal = Decimal("0.00")
            for stl_file in batch_files:
                try:
                    quote = Quote.objects.get(stl_file=stl_file, customer=customer)
                except Quote.DoesNotExist:
                    # Skip files without quote
                    continue
                OrderItem.objects.create(
                    order=order,
                    stl_file=stl_file,
                    quote=quote,
                    quantity=quote.quantity,
                    unit_price=quote.unit_price,
                    total_price=quote.total_price
                )
                subtotal += quote.total_price

            # Update order totals now that items are added
            order.subtotal = subtotal
            order.total_price = subtotal + shipping_cost
            order.save(update_fields=["subtotal", "total_price"])

            # Orchestrate Zoho folder creation and streaming uploads
            try:
                from zoho_app.utils import (
                    create_folder_zoho,
                    get_valid_access_token,
                    schedule_delete_folder_if_unpaid,
                    stream_upload_file,
                )
                parent_id = getattr(settings, "ZOHO_DEFAULT_PARENT_FOLDER_ID", None)
                if parent_id:
                    token = get_valid_access_token()
                    if not token:
                        logger.warning("Zoho token missing; skipping upload")
                    else:
                        # Create order folder
                        folder_id, _, _ = create_folder_zoho(parent_id, token, f"order-{order.id}")
                        # persist folder id on order
                        try:
                            order.workdrive_folder_id = folder_id
                            order.save(update_fields=["workdrive_folder_id"])
                        except Exception:
                            logger.exception("Failed to persist workdrive_folder_id for order %s", order.id)
                        # Upload all batch files via stream API
                        for idx, stl_file in enumerate(batch_files, start=1):
                            try:
                                file_obj = stl_file.file
                                filename = stl_file.file_name
                                file_bytes = file_obj.read()
                                # reset pointer for safety
                                try:
                                    file_obj.seek(0)
                                except Exception:
                                    pass
                                stream_upload_file(folder_id, token, filename, file_bytes)
                            except Exception:
                                logger.exception("Stream upload failed for STL %s (order %s)", stl_file.id, order.id)
                        # schedule deletion if unpaid in 5 minutes (300s)
                        schedule_delete_folder_if_unpaid(str(order.id), folder_id, delay_seconds=300)
                else:
                    logger.warning("ZOHO_DEFAULT_PARENT_FOLDER_ID not configured; skipping upload")
            except Exception:
                logger.exception("Zoho stream upload orchestration failed for order %s", order.id)

            return Response({
                "order_id": order.id,
                "carrier": carrier,
                "total_price": order.total_price
            }, status=status.HTTP_201_CREATED)

        except Exception as e:
            import traceback
            traceback.print_exc()
            return Response(
                {"error": str(e), "type": e.__class__.__name__},
                status=status.HTTP_400_BAD_REQUEST
            )



stripe.api_key = settings.STRIPE_SECRET_KEY

class CreateStripeCheckoutAPIView(APIView):
    """
    GET /api/payment/checkout/<order_id>/
    Returns Stripe Checkout URL for the given order
    """

    def get(self, request, order_id):
        # Fetch order
        order = get_object_or_404(Order, id=order_id)

        try:
            # Create Stripe Checkout Session
            checkout_session = stripe.checkout.Session.create(
                payment_method_types=["card"],
                line_items=[
                    {
                        "price_data": {
                            "currency": "usd",  # or your currency
                            "product_data": {
                                "name": f"Order {order.id}",
                            },
                            "unit_amount": int(order.total_price * 100),  # Stripe uses cents
                        },
                        "quantity": 1,
                    }
                ],
                mode="payment",
                success_url="http://localhost:8000/payment/success?session_id={CHECKOUT_SESSION_ID}",  # change frontend URL
                cancel_url="http://localhost:8000/payment/cancel",
                metadata={   # FIX: always attach order_id
                    "order_id": str(order.id)
                }
            )

            return Response(
                {
                    "status": 200,
                    "message": "Stripe checkout created successfully",
                    "checkout_url": checkout_session.url,
                },
                status=status.HTTP_200_OK,
            )

        except Exception as e:
            return Response(
                {"status": 400, "message": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )


@csrf_exempt
def stripe_webhook(request):
    """
    Stripe webhook endpoint.
    - Verifies signature
    - Handles checkout.session.completed, checkout.session.expired and payment_failed
    - Always returns HTTP 200 on handled events to avoid retry storms for non-fatal errors
    """
    payload = request.body
    sig_header = request.META.get("HTTP_STRIPE_SIGNATURE")
    endpoint_secret = getattr(settings, "STRIPE_WEBHOOK_SECRET", None)

    if not endpoint_secret:
        logger.error("STRIPE_WEBHOOK_SECRET not configured in settings.")
        # Return 500 because this is a server misconfiguration
        return JsonResponse({"error": "Webhook secret not configured"}, status=500)

    try:
        # construct_event expects bytes (request.body) and will raise on invalid sig/payload
        event = stripe.Webhook.construct_event(payload, sig_header, endpoint_secret)
    except ValueError:
        # Invalid payload
        logger.warning("Stripe webhook: invalid payload")
        return JsonResponse({"error": "Invalid payload"}, status=400)
    except stripe.error.SignatureVerificationError:
        # Invalid signature
        logger.warning("Stripe webhook: invalid signature")
        return JsonResponse({"error": "Invalid signature"}, status=400)
    except Exception as exc:
        # unexpected error during verification
        logger.exception("Unexpected error verifying stripe signature: %s", exc)
        # A 400 is appropriate here (bad request)
        return JsonResponse({"error": "Webhook verification failed"}, status=400)

    event_type = event.get("type")
    logger.info("🔔 Stripe event received: %s", event_type)

    # Defensive: get the session object safely
    session = event.get("data", {}).get("object", {})

    try:
        if event_type == "checkout.session.completed":
            logger.debug("✅ Session completed payload: %s", session)
            order_id = session.get("metadata", {}).get("order_id")
            logger.info("🔑 Extracted order_id: %s", order_id)

            if order_id:
                try:
                    order = Order.objects.get(id=order_id)
                    order.payment_status = "done"
                    order.save(update_fields=["payment_status"])
                    logger.info("🎉 Order %s marked as DONE", order_id)
                except Order.DoesNotExist:
                    logger.warning("⚠️ Order %s not found in DB", order_id)
                    # We still continue — nothing to upload if order missing
                    order = None

                # Skipping optional WorkDrive upload integration.

        elif event_type in ("checkout.session.expired", "payment_failed"):
            logger.debug("Payment failure/expired event payload: %s", session)
            order_id = session.get("metadata", {}).get("order_id")
            logger.info("❌ Payment failed/expired for order_id: %s", order_id)
            if order_id:
                try:
                    order = Order.objects.get(id=order_id)
                    order.payment_status = "failed"
                    order.save(update_fields=["payment_status"])
                    logger.info("❌ Order %s marked as FAILED", order_id)
                except Order.DoesNotExist:
                    logger.warning("⚠️ Order %s not found in DB", order_id)

        else:
            # Optionally handle other event types or just log them
            logger.info("Unhandled event type received: %s", event_type)

    except Exception:
        # Catch any unexpected error in event handling so webhook never returns 500
        logger.exception("Unhandled exception while processing Stripe event: %s", event_type)

    # Always acknowledge receipt (200) unless you intentionally want Stripe to retry
    return JsonResponse({"status": "success"})


class InstantQuoteView(APIView):
    """
    POST /api/customer/instant-quote/
    Body:
      {
        "items": [
          {"volume_cm3": 123.4, "material_id": "uuid", "quantity": 2}
        ],
        "unit_id": "uuid",              # unit used for material pricing (e.g., cm3)
        "markup_percent": 0,             # optional, default 0
        "address_id": "uuid",           # destination for shipping
        "size": "S|M|L"                  # bounding box size for courier
      }

    Formula: Volume × Material Rate × Quantity + Shipping + Markup
    Minimum order value: USD $20.
    Shipping: NZ local courier based on size (S/M/L) via GSS rates.
    """

    def post(self, request):
        try:
            data = request.data
            items = data.get("items", [])
            unit_id = data.get("unit_id")
            address_id = data.get("address_id")
            size = data.get("size")
            markup_percent = Decimal(str(data.get("markup_percent", 0)))

            if not items or not unit_id or not address_id or not size:
                return Response({"error": "items, unit_id, address_id and size are required"}, status=400)

            # Resolve unit
            unit = Unit.objects.filter(id=unit_id).first()
            if not unit:
                return Response({"error": "Invalid unit_id"}, status=400)

            # Compute material-based price per item
            items_breakdown = []
            materials_total = Decimal("0.00")
            for it in items:
                volume = Decimal(str(it.get("volume_cm3", 0)))
                material_id = it.get("material_id")
                quantity = int(it.get("quantity", 1))

                if volume <= 0 or not material_id or quantity <= 0:
                    return Response({"error": "Each item needs volume_cm3>0, material_id and quantity>0"}, status=400)

                material = Material.objects.filter(id=material_id).first()
                if not material:
                    return Response({"error": f"Invalid material_id: {material_id}"}, status=400)

                pricing = MaterialPricing.objects.filter(material=material, unit=unit, status="Active").first()
                if not pricing:
                    return Response({"error": f"No active pricing for material {material.name} with unit {unit.name}"}, status=400)

                material_rate = Decimal(str(pricing.cost))  # per unit
                base_cost = volume * material_rate * quantity
                items_breakdown.append({
                    "material": material.name,
                    "unit": unit.name,
                    "volume_cm3": str(volume),
                    "rate_per_unit": str(material_rate),
                    "quantity": quantity,
                    "base_cost": str(base_cost)
                })
                materials_total += base_cost

            # Shipping via GSS based on size + address
            addr = CustomerAddress.objects.filter(id=address_id).select_related("customer", "country").first()
            if not addr:
                return Response({"error": "Invalid address_id"}, status=400)

            destination_contact = {
                "Id": 0,
                "Name": addr.customer.name,
                "Address": {
                    "BuildingName": "",
                    "StreetAddress": addr.address_line1,
                    "Suburb": addr.address_line2 or "",
                    "City": addr.city,
                    "PostCode": addr.postal_code or "",
                    "CountryCode": get_country_code(addr.country.name) if addr.country else "NZ",
                },
                "ContactPerson": addr.customer.name,
                "PhoneNumber": addr.customer.phone or "",
                "Email": addr.customer.email or "",
            }
            origin_contact = make_gss_contact_from_setting_origin()

            size_packages = make_gss_packages_from_size(size)
            if not size_packages:
                return Response({"error": "Invalid size. Use S, M or L."}, status=400)

            gss_rates = get_rates(origin_contact, destination_contact, size_packages, delivery_ref="INSTANT-QUOTE")

            # Choose cheapest shipping Cost from GSS response
            shipping_cost = Decimal("0.00")
            try:
                if isinstance(gss_rates, list) and gss_rates:
                    costs = [Decimal(str(o.get("Cost", 0))) for o in gss_rates if "Cost" in o]
                    shipping_cost = min(costs) if costs else Decimal("0.00")
                elif isinstance(gss_rates, dict) and "rates" in gss_rates:
                    costs = [Decimal(str(o.get("Cost", 0))) for o in gss_rates.get("rates", [])]
                    shipping_cost = min(costs) if costs else Decimal("0.00")
            except Exception:
                shipping_cost = Decimal("0.00")

            # Markup
            markup_amount = (materials_total + shipping_cost) * (markup_percent / Decimal("100"))

            # Total with min order value 20 USD
            total = materials_total + shipping_cost + markup_amount
            if total < Decimal("20.00"):
                total = Decimal("20.00")

            return Response({
                "items": items_breakdown,
                "materials_total": str(materials_total),
                "shipping": str(shipping_cost),
                "markup_percent": str(markup_percent),
                "markup_amount": str(markup_amount),
                "total": str(total)
            })
        except Exception as exc:
            return Response({"error": str(exc)}, status=400)