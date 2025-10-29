import os
import uuid
from uuid import uuid4

from django.conf import settings
from django.contrib.auth.models import AbstractUser, Group
from django.db import models

STATUS_CHOICES = [
    ("Active", "Active"),
    ("Inactive", "Inactive"),
]


# Create your models here.
def user_profile_pic_path(instance, filename):
    return os.path.join(str(instance.id), "profile_pic", filename)


class User(AbstractUser):
    id = models.UUIDField(default=uuid4, primary_key=True, editable=False)
    user_code = models.CharField(max_length=20, unique=True, blank=True, null=True)
    email = models.EmailField(unique=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="Active")
    profile_pic = models.ImageField(upload_to=user_profile_pic_path, blank=True, null=True)
    mobile_number = models.CharField(max_length=15, blank=True, null=True)
    alternate_mobile_number = models.CharField(max_length=15, blank=True, null=True)
    location = models.ForeignKey('Location', related_name="users", on_delete=models.SET_NULL, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    class Meta:
        verbose_name = "User"
        verbose_name_plural = "Users"
        db_table = "user"

    def __str__(self):
        return self.username


class GroupProfile(models.Model):
    id = models.UUIDField(default=uuid.uuid4, primary_key=True, editable=False)
    group = models.OneToOneField(Group, on_delete=models.CASCADE, related_name="profile")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="Active")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Group Profile"
        verbose_name_plural = "Group Profiles"
        db_table = "group_profile"

    def __str__(self):
        return f"{self.group.name} ({self.status})"


class ModulePermission(models.Model):
    id = models.UUIDField(default=uuid.uuid4, primary_key=True, editable=False)
    group = models.ForeignKey(
        Group,
        on_delete=models.CASCADE,
        related_name="module_permissions"
    )
    model_name = models.CharField(max_length=100)  # e.g., "PricingAndMaterial", "Reports"
    can_create = models.BooleanField(default=False)
    can_read = models.BooleanField(default=False)
    can_update = models.BooleanField(default=False)
    can_delete = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("group", "model_name")
        verbose_name = "Module Permission"
        verbose_name_plural = "Module Permissions"
        db_table = "module_permission"

    def __str__(self):
        return f"{self.group.name} - {self.model_name}"


class Location(models.Model):
    id = models.UUIDField(default=uuid.uuid4, primary_key=True, editable=False)
    city_name = models.CharField(max_length=100, unique=True)
    state = models.CharField(max_length=100, blank=True, null=True)
    country = models.CharField(max_length=100, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Location"
        verbose_name_plural = "Locations"

    def __str__(self):
        return self.city_name


# class Customer(models.Model):
#     """
#     Customer details synced from Zoho
#     """
#     id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
#     zoho_id = models.CharField(max_length=100, unique=True, null=True, blank=True)  # Zoho Customer ID
#     customer_code = models.CharField(max_length=20, unique=True)  # e.g., CUS001
#     name = models.CharField(max_length=200)
#     email = models.EmailField(unique=True)
#     phone = models.CharField(max_length=15, blank=True, null=True)
#     alternate_phone = models.CharField(max_length=15, blank=True, null=True)
#     address = models.TextField(blank=True, null=True)
#
#     created_by = models.ForeignKey(
#         settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="customers_created"
#     )
#     updated_by = models.ForeignKey(
#         settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="customers_updated"
#     )
#     created_at = models.DateTimeField(auto_now_add=True)
#     updated_at = models.DateTimeField(auto_now=True)
#
#     class Meta:
#         verbose_name = "Customer"
#         verbose_name_plural = "Customers"
#
#     def __str__(self):
#         return f"{self.customer_code} - {self.name}"


class MaterialPricing(models.Model):
    """
    Combined Material + Pricing details, synced from Zoho Items
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    zoho_id = models.CharField(max_length=100, unique=True, null=True, blank=True)  # Zoho Item ID
    material_code = models.CharField(max_length=20, unique=True)  # e.g., MAT001
    name = models.CharField(max_length=100)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="Active")
    # unit = models.CharField(max_length=50, help_text="Unit of measurement (e.g., kg, meter, pcs)")
    base_price = models.DecimalField(max_digits=10, decimal_places=2)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="materials_created"
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="materials_updated"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Material Pricing"
        verbose_name_plural = "Material Pricings"

    def __str__(self):
        return f"{self.material_code} - {self.name}"

#
# class Order(models.Model):
#     """
#     Orders placed by customers, synced from Zoho
#     """
#     ORDER_STATUS_CHOICES = [
#         ("pending", "Pending"),
#         ("processing", "Processing"),
#         ("completed", "Completed"),
#         ("cancelled", "Cancelled"),
#     ]
#
#     id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
#     zoho_id = models.CharField(max_length=100, unique=True, null=True, blank=True)  # Zoho Order ID
#     order_code = models.CharField(max_length=20, unique=True)  # e.g., ORD001
#     customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="orders")
#     material = models.ForeignKey(MaterialPricing, on_delete=models.CASCADE, related_name="orders")
#     quantity = models.PositiveIntegerField()
#     price_per_unit = models.DecimalField(max_digits=10, decimal_places=2)
#     total_price = models.DecimalField(max_digits=12, decimal_places=2, editable=False)
#     status = models.CharField(max_length=20, choices=ORDER_STATUS_CHOICES, default="pending")
#
#     created_by = models.ForeignKey(
#         settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="orders_created"
#     )
#     updated_by = models.ForeignKey(
#         settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="orders_updated"
#     )
#     created_at = models.DateTimeField(auto_now_add=True)
#     updated_at = models.DateTimeField(auto_now=True)
#
#     class Meta:
#         verbose_name = "Order"
#         verbose_name_plural = "Orders"
#
#     def save(self, *args, **kwargs):
#         self.total_price = self.quantity * self.price_per_unit
#         super().save(*args, **kwargs)
#
#     def __str__(self):
#         return f"{self.order_code} - {self.customer.name} ({self.status})"
