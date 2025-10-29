from django.conf import settings
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.core.mail import send_mail
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from jwt.utils import force_bytes
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from admin_app.models import User, GroupProfile, ModulePermission, Location, MaterialPricing


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    username_field = "email"

    PROJECT_APPS = ["admin_app"]  # replace with your apps

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        return token

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        user = self.user

        # Basic user info
        data["user_id"] = str(user.id)
        data["username"] = user.username
        data["profile_pic"] = user.profile_pic.url if getattr(user, "profile_pic", None) else ""

        # Roles / groups
        if user.is_superuser:
            data["role_name"] = ["SuperAdmin"]
        else:
            data["role_name"] = list(user.groups.values_list("name", flat=True))

        # Permissions
        if user.is_superuser:
            all_permissions = ModulePermission.objects.all()
            merged = {}
            for p in all_permissions:
                merged[p.model_name] = {
                    "name": p.model_name,
                    "can_create": True,
                    "can_read": True,
                    "can_update": True,
                    "can_delete": True,
                }
            permissions = list(merged.values())

        else:
            # Normal user: merge permissions from their groups
            permissions_qs = ModulePermission.objects.filter(group__in=user.groups.all())
            merged = {}
            for p in permissions_qs:
                if p.model_name not in merged:
                    merged[p.model_name] = {
                        "name": p.model_name,
                        "can_create": p.can_create,
                        "can_read": p.can_read,
                        "can_update": p.can_update,
                        "can_delete": p.can_delete,
                    }
                else:
                    merged[p.model_name]["can_create"] |= p.can_create
                    merged[p.model_name]["can_read"] |= p.can_read
                    merged[p.model_name]["can_update"] |= p.can_update
                    merged[p.model_name]["can_delete"] |= p.can_delete
            permissions = list(merged.values())

        data["permissions"] = permissions

        return data


class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()

    def validate_email(self, value):
        if not User.objects.filter(email=value).exists():
            raise serializers.ValidationError("User with this email does not exist.")
        return value

    def send_reset_email(self, user):
        token = PasswordResetTokenGenerator().make_token(user)
        uid = urlsafe_base64_encode(force_bytes(str(user.pk)))
        reset_link = f"{settings.FRONTEND_URL}/reset-password/{uid}/{token}/"
        print(reset_link)

        send_mail(
            subject="Password Reset Request",
            message=f"Click the link below to reset your password:\n\n{reset_link}",
            from_email=settings.EMAIL_HOST_USER,
            recipient_list=[user.email],
        )


class ResetPasswordSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(write_only=True, validators=[validate_password])
    confirm_password = serializers.CharField(write_only=True)

    def validate(self, data):
        if data['new_password'] != data['confirm_password']:
            raise serializers.ValidationError({"password": "Passwords do not match."})
        return data

    def save(self):
        uid = self.validated_data['uid']
        token = self.validated_data['token']
        new_password = self.validated_data['new_password']

        try:
            user_id = force_str(urlsafe_base64_decode(uid))
            user = User.objects.get(pk=user_id)
        except (TypeError, ValueError, OverflowError, User.DoesNotExist):
            raise serializers.ValidationError({"error": "Invalid UID or token."})

        if not PasswordResetTokenGenerator().check_token(user, token):
            raise serializers.ValidationError({"error": "Invalid token."})

        user.set_password(new_password)
        user.save()
        return user


class GroupSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="profile.id", read_only=True)
    status = serializers.CharField(source="profile.status", default="Active")
    created_at = serializers.DateTimeField(source="profile.created_at", read_only=True)

    class Meta:
        model = Group
        fields = ["id", "name", "status", "created_at"]

    def validate_status(self, value):
        """Normalize status input (case-insensitive)."""
        return value.strip().capitalize()

    def create(self, validated_data):
        profile_data = validated_data.pop("profile", {})
        group = Group.objects.create(**validated_data)
        GroupProfile.objects.create(group=group, **profile_data)
        return group

    def update(self, instance, validated_data):
        profile_data = validated_data.pop("profile", {})
        instance.name = validated_data.get("name", instance.name)
        instance.save()

        if profile_data:
            instance.profile.status = profile_data.get("status", instance.profile.status)
            instance.profile.save()

        return instance


class ModulePermissionSerializer(serializers.ModelSerializer):
    group = serializers.SerializerMethodField()

    class Meta:
        model = ModulePermission
        fields = ["id", "group", "model_name", "can_create", "can_read", "can_update", "can_delete", "created_at"]

    def get_group(self, obj):
        try:
            return obj.group.profile.id  # return UUID from GroupProfile
        except GroupProfile.DoesNotExist:
            return None


class PermissionItemSerializer(serializers.Serializer):
    model_name = serializers.CharField()
    can_create = serializers.BooleanField(required=False, default=False)
    can_read = serializers.BooleanField(required=False, default=False)
    can_update = serializers.BooleanField(required=False, default=False)
    can_delete = serializers.BooleanField(required=False, default=False)


class BulkAssignSerializer(serializers.Serializer):
    group = serializers.UUIDField(help_text="GroupProfile ID")
    permissions = serializers.ListSerializer(child=PermissionItemSerializer())


class BulkRemoveSerializer(serializers.Serializer):
    group = serializers.UUIDField(help_text="GroupProfile ID")
    models = serializers.ListField(child=serializers.CharField())


class GroupWithPermissionsSerializer(GroupSerializer):
    permissions = serializers.SerializerMethodField()

    class Meta(GroupSerializer.Meta):
        fields = GroupSerializer.Meta.fields + ["permissions"]

    def get_permissions(self, obj):
        qs = ModulePermission.objects.filter(group=obj)
        return ModulePermissionSerializer(qs, many=True).data


class LocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Location
        fields = ["id", "city_name", "state", "country"]


class UserSerializer(serializers.ModelSerializer):
    group_profile_id = serializers.UUIDField(write_only=True, required=False)
    group_profile = serializers.SerializerMethodField(read_only=True)
    location = LocationSerializer(read_only=True)
    location_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = User
        fields = [
            "id", "user_code", "first_name", "last_name", "email", "mobile_number", "alternate_mobile_number", "status",
            "created_at", "updated_at", "group_profile_id", "group_profile", "location", "location_id", "profile_pic"
        ]
        read_only_fields = ["id", "created_at", "updated_at", "group_profile", "location"]

    # Nested group profile for response
    def get_group_profile(self, obj):
        if obj.is_superuser:
            return {
                "id": None,
                "group_name": "SuperAdmin",
                "status": "Active"
            }
        try:
            group = obj.groups.get()
            profile = GroupProfile.objects.get(group=group)
            return {
                "id": str(profile.id),
                "group_name": profile.group.name,
                "status": profile.status
            }
        except (Group.DoesNotExist, GroupProfile.DoesNotExist):
            return None

    # Validation for mobile numbers
    def validate_mobile_number(self, value):
        digits_only = ''.join(filter(str.isdigit, str(value)))
        if len(digits_only) != 10:
            raise serializers.ValidationError("Mobile number must be exactly 10 digits.")
        return value

    def validate_alternate_mobile_number(self, value):
        if value:
            digits_only = ''.join(filter(str.isdigit, str(value)))
            if len(digits_only) != 10:
                raise serializers.ValidationError("Alternate mobile number must be exactly 10 digits.")
        return value

    def validate_status(self, value):
        if value.lower() not in ["active", "inactive"]:
            raise serializers.ValidationError("Status must be either 'Active' or 'Inactive'.")
        return value.capitalize()

    # Create method
    def create(self, validated_data):
        validated_data['username'] = validated_data.get('email')
        location_id = validated_data.pop("location_id", None)
        group_profile_id = validated_data.pop("group_profile_id")

        try:
            group_profile = GroupProfile.objects.get(id=group_profile_id)
        except GroupProfile.DoesNotExist:
            raise serializers.ValidationError({"group_profile_id": "Invalid group_profile_id"})

        user = User.objects.create(**validated_data)
        user.groups.add(group_profile.group)

        if location_id:
            try:
                location = Location.objects.get(id=location_id)
                user.location = location
                user.save()
            except Location.DoesNotExist:
                raise serializers.ValidationError({"location_id": "Invalid location_id"})

        return user

    # Update method (works for PATCH too)
    def update(self, instance, validated_data):
        location_id = validated_data.pop("location_id", None)
        group_profile_id = validated_data.pop("group_profile_id", None)

        if "status" in validated_data:
            validated_data["status"] = validated_data["status"].capitalize()

        # Update fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)

        # Update group
        if group_profile_id:
            try:
                group_profile = GroupProfile.objects.get(id=group_profile_id)
                instance.groups.clear()
                instance.groups.add(group_profile.group)
            except GroupProfile.DoesNotExist:
                raise serializers.ValidationError({"group_profile_id": "Invalid group_profile_id"})

        # Update location
        if location_id is not None:
            if location_id == "":
                instance.location = None
            else:
                try:
                    location = Location.objects.get(id=location_id)
                    instance.location = location
                except Location.DoesNotExist:
                    raise serializers.ValidationError({"location_id": "Invalid location_id"})

        instance.save()
        return instance


class LocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Location
        fields = ["id", "city_name", "state", "country", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


class EditProfilePicSerializer(serializers.ModelSerializer):
    profile_pic = serializers.ImageField(required=True)

    class Meta:
        model = User
        fields = ["profile_pic"]

    def update(self, instance, validated_data):
        new_pic = validated_data.get("profile_pic")

        if new_pic:
            # Delete old profile pic from storage if it exists
            if instance.profile_pic and instance.profile_pic.name:
                instance.profile_pic.delete(save=False)

            # Save the new one
            instance.profile_pic = new_pic
            instance.save()

        return instance


class MaterialPricingSerializer(serializers.ModelSerializer):
    class Meta:
        model = MaterialPricing
        fields = "__all__"
        read_only_fields = ("id", "created_by", "updated_by", "created_at", "updated_at")
