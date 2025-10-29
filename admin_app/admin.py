from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import UserCreationForm, UserChangeForm

from admin_app.models import User, Location
from customer_app.models import Country, Material, Unit, MaterialPricing


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    add_form = UserCreationForm
    form = UserChangeForm
    model = User

    list_display = ("id", "username", "email", "status", "created_at")
    search_fields = ("username", "email")
    list_filter = ("status", "created_at")

    fieldsets = (
        (None, {"fields": ("username", "password")}),
        ("Personal Info",
         {"fields": ("first_name", "last_name", "email", "profile_pic", "mobile_number", "alternate_mobile_number")}),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Important Dates", {"fields": ("last_login", "date_joined")}),
    )

    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": (
                "username", "email", "password1", "password2",
                "profile_pic", "mobile_number", "alternate_mobile_number",
                "is_staff", "is_active"
            ),
        }),
    )


@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    list_display = ("city_name", "state", "country", "created_at", "updated_at")
    search_fields = ("city_name", "state", "country")
    list_filter = ("country", "state")
    ordering = ("city_name",)


@admin.register(Country)
class CountryAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "created_at", "updated_at")
    search_fields = ("name", "code")



@admin.register(Material)
class MaterialAdmin(admin.ModelAdmin):
    list_display = ("material_id", "name", "status", "created_at")
    search_fields = ("name", "material_id")
    list_filter = ("status",)


@admin.register(Unit)
class UnitAdmin(admin.ModelAdmin):
    list_display = ("name", "multiplier")
    search_fields = ("name",)


@admin.register(MaterialPricing)
class MaterialPricingAdmin(admin.ModelAdmin):
    list_display = ("material", "unit", "cost", "status")
    list_filter = ("status", "material")
    search_fields = ("material__name", "unit__name")