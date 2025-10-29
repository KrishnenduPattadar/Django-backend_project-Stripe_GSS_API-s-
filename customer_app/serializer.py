import random
import trimesh
from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers

from customer_app.models import Country, Customer, CustomerAddress, CustomerOTP, STLFile, Material, Unit, \
    MaterialPricing, Quote, Order, OrderItem
from customer_app.utils import format_file_size


class CountrySerializer(serializers.ModelSerializer):
    class Meta:
        model = Country
        fields = ["id", "name", "code"]


class CustomerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = [
            "id", "customer_code", "name", "email", "phone", "alternate_phone", "created_at", "updated_at"
        ]
        read_only_fields = ["customer_code", "created_at", "updated_at"]


class CustomerAddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomerAddress
        fields = [
            "id", "customer", "address_line1", "address_line2",
            "city", "state", "country", "postal_code",
            "created_at", "updated_at"
        ]


class SendOTPSerializer(serializers.Serializer):
    email = serializers.EmailField()

    def create_otp(self, customer):
        otp_code = str(random.randint(100000, 999999))
        expires_at = timezone.now() + timedelta(minutes=5)
        CustomerOTP.objects.create(customer=customer, otp_code=otp_code, expires_at=expires_at)
        # plug in your email/SMS service here
        return otp_code


class VerifyOTPSerializer(serializers.Serializer):
    email = serializers.EmailField()
    otp_code = serializers.CharField(max_length=6)


class ResendOTPSerializer(serializers.Serializer):
    email = serializers.EmailField()

class STLFileUploadSerializer(serializers.ModelSerializer):
    file = serializers.FileField(write_only=True)
    file_name = serializers.CharField(read_only=True)
    file_size_format = serializers.SerializerMethodField(read_only=True)
    id = serializers.UUIDField(read_only=True)

    class Meta:
        model = STLFile
        fields = ["id", "file", "file_name", "file_size_format"]

    def get_file_size_format(self, obj):
        return format_file_size(obj.file_size)

    def validate_file(self, value):
        """
        Validate uploaded STL file using Trimesh.
        Ensures the file is a valid, non-empty STL geometry.
        """
        # ✅ 1. Check extension
        if not value.name.lower().endswith(".stl"):
            raise serializers.ValidationError("Only STL files are supported.")

        # ✅ 2. Check file size
        max_size = 500 * 1024 * 1024  # 500 MB
        if value.size > max_size:
            raise serializers.ValidationError("Maximum file size allowed is 500 MB.")

        # ✅ 3. Validate using trimesh
        try:
            # Load mesh from uploaded file
            mesh = trimesh.load(value, file_type="stl", force="mesh")

            # Check geometry validity
            if mesh.is_empty:
                raise serializers.ValidationError("STL file is empty or contains no valid geometry.")

            if not mesh.is_volume and not mesh.is_watertight:
                raise serializers.ValidationError("STL file mesh is not watertight (open or broken surface).")

        except Exception as e:
            raise serializers.ValidationError(f"Invalid STL file: {str(e)}")

        # ✅ 4. Reset file pointer before saving (important)
        value.seek(0)
        return value

    def create(self, validated_data):
        """
        Create the STLFile instance and attach upload batch & customer info.
        """
        customer = self.context.get("customer")
        file_obj = validated_data["file"]
        batch_id = self.context.get("upload_batch_id")

        stl_file = STLFile.objects.create(
            customer=customer,
            file=file_obj,
            file_name=file_obj.name,
            file_size=file_obj.size,
            upload_batch_id=batch_id,
        )
        return stl_file
# class STLFileUploadSerializer(serializers.ModelSerializer):
#     file = serializers.FileField(write_only=True)
#     file_name = serializers.CharField(read_only=True)
#     file_size_format = serializers.SerializerMethodField(read_only=True)
#     id = serializers.UUIDField(read_only=True)

#     class Meta:
#         model = STLFile
#         fields = ["id", "file", "file_name", "file_size_format"]

#     def get_file_size_format(self, obj):
#         return format_file_size(obj.file_size)

#     def validate_file(self, value):
#         if not value.name.lower().endswith('.stl'):
#             raise serializers.ValidationError("Only STL files are supported.")
#         max_size = 500 * 1024 * 1024  # 500 MB
#         if value.size > max_size:
#             raise serializers.ValidationError("Maximum file size allowed is 500MB.")
#         return value

#     def create(self, validated_data):
#         customer = self.context.get("customer")
#         file_obj = validated_data["file"]
#         batch_id = self.context.get("upload_batch_id")  #

#         stl_file = STLFile.objects.create(
#             customer=customer,
#             file=file_obj,
#             file_name=file_obj.name,
#             file_size=file_obj.size,
#             upload_batch_id=batch_id
#         )
#         return stl_file


class MaterialSerializer(serializers.ModelSerializer):
    class Meta:
        model = Material
        fields = "__all__"


class UnitSerializer(serializers.ModelSerializer):
    class Meta:
        model = Unit
        fields = "__all__"


class MaterialPricingSerializer(serializers.ModelSerializer):
    material = MaterialSerializer(read_only=True)
    unit = UnitSerializer(read_only=True)

    class Meta:
        model = MaterialPricing
        fields = "__all__"


class QuoteSerializer(serializers.ModelSerializer):
    material_id = serializers.UUIDField(source="material.id", read_only=True)
    material_code = serializers.CharField(source="material.material_id", read_only=True)
    material_name = serializers.CharField(source="material.name", read_only=True)

    unit_id = serializers.UUIDField(source="unit.id", read_only=True)
    unit_name = serializers.CharField(source="unit.name", read_only=True)

    class Meta:
        model = Quote
        fields = [
            "id",
            "material_id",
            "material_code",
            "material_name",
            "unit_id",
            "unit_name",
            "quantity",
            "unit_price",
            "total_price",
        ]


class STLFileSerializer(serializers.ModelSerializer):
    quote = QuoteSerializer(read_only=True)
    file_size_format = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = STLFile
        fields = [
            "id",
            "file_name",
            "file_size_format",
            "uploaded_at",
            "workdrive_file_id",
            "quote",
        ]

    def get_file_size_format(self, obj):
        return format_file_size(obj.file_size)


class UpdateQuoteSerializer(serializers.Serializer):
    material_id = serializers.UUIDField(required=False)
    unit_id = serializers.UUIDField(required=False)
    quantity = serializers.IntegerField(min_value=1, required=False)

    def validate_material_id(self, value):
        if not Material.objects.filter(id=value).exists():
            raise serializers.ValidationError("Material not found.")
        return value

    def validate_unit_id(self, value):
        if not Unit.objects.filter(id=value).exists():
            raise serializers.ValidationError("Unit not found.")
        return value

    # def update(self, instance: Quote, validated_data):
    #     # Fetch objects using the UUIDs
    #     material = Material.objects.get(id=validated_data["material_id"])
    #     unit = Unit.objects.get(id=validated_data["unit_id"])
    #
    #     instance.material = material
    #     instance.unit = unit
    #     instance.quantity = validated_data["quantity"]
    #
    #     # Example unit price logic (adjust if you use MaterialPricing model)
    #     instance.unit_price = getattr(material, "price", 0)
    #     instance.total_price = instance.unit_price * instance.quantity
    #
    #     instance.save(update_fields=["material", "unit", "quantity", "unit_price", "total_price"])
    #     return instance


class MaterialPricingListSerializer(serializers.ModelSerializer):
    unit_id = serializers.UUIDField(source="unit.id", read_only=True)
    unit_name = serializers.CharField(source="unit.name", read_only=True)

    class Meta:
        model = MaterialPricing
        fields = ["unit_id", "unit_name", "cost", "status"]


class MaterialWithPricingSerializer(serializers.ModelSerializer):
    pricing = MaterialPricingListSerializer(many=True, read_only=True)

    class Meta:
        model = Material
        fields = ["id", "material_id", "name", "status", "pricing"]


class OrderItemSummarySerializer(serializers.ModelSerializer):
    file_size_format = serializers.SerializerMethodField()
    material_name = serializers.CharField(source="quote.material.material_name", read_only=True)
    unit_name = serializers.CharField(source="quote.unit.unit_name", read_only=True)

    class Meta:
        model = OrderItem
        fields = [
            "id",
            "file_name",
            "file_size",
            "file_size_format",
            "uploaded_at",
            "material_name",
            "unit_name",
            "quantity",
            "unit_price",
            "total_price",
        ]

    def get_file_size_format(self, obj):
        return format_file_size(obj.file_size)


class OrderSummarySerializer(serializers.ModelSerializer):
    total_items = serializers.SerializerMethodField()
    total_quantity = serializers.SerializerMethodField()
    subtotal = serializers.SerializerMethodField()
    grand_total = serializers.SerializerMethodField()
    items = OrderItemSummarySerializer(many=True, source="order_items")

    class Meta:
        model = Order
        fields = [
            "total_items",
            "total_quantity",
            "subtotal",
            "shipping_price",
            "grand_total",
            "items",
        ]

    def get_total_items(self, obj):
        return obj.order_items.count()

    def get_total_quantity(self, obj):
        return sum(item.quantity for item in obj.order_items.all())

    def get_subtotal(self, obj):
        return f"{sum(item.total_price for item in obj.order_items.all()):.2f}"

    def get_grand_total(self, obj):
        subtotal = sum(item.total_price for item in obj.order_items.all())
        return f"{subtotal + float(obj.shipping_price or 0):.2f}"


NEW_ZEALAND_CITIES = {
    'auckland', 'wellington', 'christchurch', 'hamilton', 'tauranga',
    'dunedin', 'palmerston north', 'napier', 'hastings', 'rotorua',
    'new plymouth', 'whanganui', 'whangarei', 'invercargill', 'nelson',
    'gisborne', 'blenheim', 'greymouth', 'lower hutt', 'upper hutt',
    'porirua', 'queenstown', 'timaru', 'masterton', 'taupo', 'ashburton',
    'picton', 'pukekohe'
}

class CustomerProfileSerializer(serializers.ModelSerializer):
    # Readable country info in output
    country_detail = serializers.SerializerMethodField(read_only=True)

    # Accept "country": "NZ" in input
    country = serializers.CharField(write_only=True)

    class Meta:
        model = CustomerAddress
        exclude = ["customer"]

    def get_country_detail(self, obj):
        """Return readable country info."""
        if obj.country:
            return {
                "id": str(obj.country.id),
                "name": obj.country.name,
                "code": obj.country.code,
            }
        return None

    def validate(self, attrs):
        country_code = attrs.get("country")
        city_name = attrs.get("city")

        print("🔍 VALIDATE DEBUG — country:", country_code, "type:", type(country_code))
        print("🔍 VALIDATE DEBUG — city:", city_name)

        if isinstance(country_code, str) and country_code.strip().upper() == "NZ":
            if city_name.strip().lower() not in NEW_ZEALAND_CITIES:
                raise serializers.ValidationError({
                    "city": f"'{city_name}' is not a recognized city in New Zealand."
                })

        return attrs

    def create(self, validated_data):
        from .models import Country

        country_code = validated_data.pop("country", None)
        print("🔍 CREATE DEBUG — raw country value:", country_code, "type:", type(country_code))

        country_obj = None
        if isinstance(country_code, str):
            country_obj = Country.objects.filter(code__iexact=country_code).first()
            print("🔍 CREATE DEBUG — resolved country object:", country_obj)

            if not country_obj:
                raise serializers.ValidationError({
                    "country": f"No country found with code '{country_code}'."
                })

        validated_data["country"] = country_obj
        instance = super().create(validated_data)
        print("✅ CREATE DEBUG — saved instance country:", instance.country)
        return instance
    

class CustomerProfileUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(required=False)
    phone = serializers.CharField(required=False)
    alternate_phone = serializers.CharField(required=False)
    addresses = CustomerProfileSerializer(many=True, required=False)
