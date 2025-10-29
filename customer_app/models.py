import uuid

from django.db import models
from django.utils import timezone

# Create your models here.


STATUS_CHOICES = [("Active", "Active"), ("Inactive", "Inactive")]


class Country(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=10, unique=True, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name

class Customer(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer_code = models.CharField(max_length=15, unique=True, blank=True)  # CUS20250000001
    name = models.CharField(max_length=255, null=True, blank=True)  #  allow null
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=15, blank=True, null=True)
    alternate_phone = models.CharField(max_length=15, blank=True, null=True)

    created_by = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="customers_created"
    )
    updated_by = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="customers_updated"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.customer_code} - {self.name}"

    @staticmethod
    def build_code(year: int, number: int) -> str:
        """Builds customer code: CUS + YYYY + 7-digit sequence"""
        return f"CUS{year}{number:07d}"

    @classmethod
    def generate_customer_code(cls):
        """Generates a unique 15-digit customer code"""
        year = timezone.now().year

        # Get last customer for this year
        last_customer = (
            cls.objects.filter(customer_code__startswith=f"CUS{year}")
            .order_by("-customer_code")
            .first()
        )

        if last_customer and last_customer.customer_code:
            # Extract last 7 digits
            last_number = int(last_customer.customer_code[-7:])
            new_number = last_number + 1
        else:
            new_number = 1

        return cls.build_code(year, new_number)

    def save(self, *args, **kwargs):
        if not self.customer_code:
            self.customer_code = self.generate_customer_code()
        super().save(*args, **kwargs)


class CustomerAddress(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='addresses')
    address_line1 = models.CharField(max_length=255)
    address_line2 = models.CharField(max_length=255, blank=True, null=True)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100, blank=True, null=True)
    country = models.ForeignKey(Country, on_delete=models.SET_NULL, null=True)
    postal_code = models.CharField(max_length=20, blank=True, null=True)
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.customer.name} - {self.address_line1}, {self.city}"


class Order(models.Model):
    """krish order model added by default status pending until payment done"""
    PAYMENT_STATUS_CHOICES = [
        ("pending", "Pending"),
        ("done", "Done"),
        ("failed", "Failed"),
    ]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer = models.ForeignKey("Customer", on_delete=models.CASCADE, related_name="orders")

    shipping_address = models.ForeignKey(
        CustomerAddress, on_delete=models.SET_NULL, null=True, blank=True
    )
    shipping_price = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    total_price = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)

    payment_status = models.CharField(
        max_length=10,
        choices=PAYMENT_STATUS_CHOICES,
        default="pending",
    )

    # Zoho WorkDrive folder id for this order (order-<id>)
    workdrive_folder_id = models.CharField(max_length=255, null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def calculate_totals(self):
        """Recalculate subtotal and total price from items"""
        subtotal = sum(item.total_price for item in self.items.all())
        self.subtotal = subtotal
        self.total_price = subtotal + self.shipping_price
        self.save()

    def __str__(self):
        return f"Order {self.id} - {self.customer} ({self.payment_status})"


class OrderItem(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    stl_file = models.ForeignKey("STLFile", on_delete=models.CASCADE, related_name="order_items")
    quote = models.ForeignKey("Quote", on_delete=models.CASCADE, related_name="order_items")

    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    total_price = models.DecimalField(max_digits=10, decimal_places=2)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        self.unit_price = self.quote.unit_price
        self.total_price = self.unit_price * self.quantity
        super().save(*args, **kwargs)
        # Recalculate order totals whenever an item is saved
        self.order.calculate_totals()

    def __str__(self):
        return f"{self.stl_file.file_name} x {self.quantity} (Order {self.order.id})"


class CustomerOTP(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer = models.ForeignKey("Customer", on_delete=models.CASCADE, related_name="otps")
    otp_code = models.CharField(max_length=6)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    is_verified = models.BooleanField(default=False)

    def is_valid(self):
        """Check if OTP is still valid (within 5 mins)"""
        return timezone.now() <= self.expires_at


def stl_upload_path(instance, filename):
    return f"stl_uploads/{instance.customer.customer_code}/{filename}"


class STLFile(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="stl_files")
    file = models.FileField(upload_to=stl_upload_path)
    file_name = models.CharField(max_length=255)  # store uploaded file name
    file_size = models.BigIntegerField()  # store uploaded file size in bytes
    upload_batch_id = models.UUIDField(default=uuid.uuid4, db_index=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    workdrive_file_id = models.CharField(max_length=255, null=True, blank=True)
    # computed geometry metrics (units assumed in mm for STL)
    volume_cm3 = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    bbox_x_mm = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    bbox_y_mm = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    bbox_z_mm = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    size_code = models.CharField(max_length=1, choices=[("S","Small"),("M","Medium"),("L","Large")], null=True, blank=True)

    def __str__(self):
        return f"{self.customer.customer_code} - {self.file.name}"


class Material(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    material_id = models.CharField(max_length=20, unique=True, null=True, blank=True)
    name = models.CharField(max_length=100, unique=True)
    status = models.CharField(
        max_length=10,
        choices=[("Active", "Active"), ("Inactive", "Inactive")],
        default="Active"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.material_id or ''} - {self.name}"


class Unit(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=50, unique=True)  # e.g., mm, cm, gram
    multiplier = models.DecimalField(max_digits=10, decimal_places=2, default=1.0, null=True, blank=True)

    def __str__(self):
        return self.name

    @staticmethod
    def get_or_create_defaults():
        """Ensure common units exist."""
        defaults = [
            ("cm3", 1.00),
            ("mm", 1.00),
        ]
        created = []
        for name, mult in defaults:
            obj, _ = Unit.objects.get_or_create(name=name, defaults={"multiplier": mult})
            created.append(obj)
        return created


class MaterialPricing(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    material = models.ForeignKey(Material, on_delete=models.CASCADE, related_name="pricing")
    unit = models.ForeignKey(Unit, on_delete=models.CASCADE, related_name="pricing")
    cost = models.DecimalField(max_digits=10, decimal_places=2)  # Price per unit
    status = models.CharField(
        max_length=10,
        choices=[("Active", "Active"), ("Inactive", "Inactive")],
        default="Active"
    )

    class Meta:
        unique_together = ("material", "unit")  # one cost per material-unit pair

    def __str__(self):
        return f"{self.material.name} ({self.unit.name}) - {self.cost}"

    @staticmethod
    def seed_defaults():
        """Create a basic material and pricing if none exists."""
        # Ensure units
        Unit.get_or_create_defaults()
        # Seed three common PA12 variants with cm3 pricing if missing
        materials_to_seed = [
            ("PA12 Grey", "MAT-PA12-GREY", 0.70),
            ("PA12 Black", "MAT-PA12-BLACK", 0.75),
            ("PA12 Glass Bead", "MAT-PA12-GLASSBEAD", 0.85),
        ]
        cm3 = Unit.objects.filter(name__iexact="cm3").first()
        if not cm3:
            return
        for name, code, cost in materials_to_seed:
            mat, _ = Material.objects.get_or_create(name=name, defaults={"material_id": code})
            MaterialPricing.objects.get_or_create(
                material=mat,
                unit=cm3,
                defaults={"cost": cost, "status": "Active"}
            )


class Quote(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer = models.ForeignKey("Customer", on_delete=models.CASCADE, related_name='customer_quote')
    stl_file = models.OneToOneField(STLFile, on_delete=models.CASCADE, related_name="quote")
    material = models.ForeignKey(Material, on_delete=models.SET_NULL, null=True, blank=True)
    unit = models.ForeignKey(Unit, on_delete=models.SET_NULL, null=True, blank=True)  # fixed
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    total_price = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def update_total(self):
        if self.unit_price and self.quantity:
            self.total_price = self.unit_price * self.quantity
        self.save()

    def __str__(self):
        return f"Quote for {self.customer.customer_code} - {self.material} ({self.quantity} {self.unit})"
