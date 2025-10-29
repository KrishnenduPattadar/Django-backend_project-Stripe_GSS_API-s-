from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.db.models import Q
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError, InvalidToken
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from admin_app.models import User, ModulePermission, GroupProfile, Location, MaterialPricing
from admin_app.pagination import standard_response, paginate_data
from admin_app.serializers import CustomTokenObtainPairSerializer, ForgotPasswordSerializer, ResetPasswordSerializer, \
    GroupSerializer, BulkRemoveSerializer, ModulePermissionSerializer, BulkAssignSerializer, \
    GroupWithPermissionsSerializer, UserSerializer, LocationSerializer, EditProfilePicSerializer, \
    MaterialPricingSerializer
from admin_app.swagger_schema import reset_password_schema, forgot_password_schema, change_password_schema, \
    logout_schema, group_list_create_schema_get, group_list_create_schema_post, group_detail_schema_get, \
    group_detail_schema_put, group_detail_schema_delete, bulk_assign_permissions_schema, bulk_remove_permissions_schema, \
    user_list_schema_get, user_list_schema_post, user_detail_schema_get, user_detail_schema_patch, \
    user_detail_schema_delete, location_list_schema_get, edit_profile_picture, list_material_pricing, \
    create_material_pricing, retrieve_material_pricing, update_material_pricing, delete_material_pricing
from admin_app.utils import HasDynamicPermission



class CustomTokenObtainPairView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        return response


class CustomTokenRefreshView(TokenRefreshView):
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)

        try:
            serializer.is_valid(raise_exception=True)
            refresh = RefreshToken(request.data.get("refresh"))
            user_id = refresh.payload.get("user_id")

            try:
                user = User.objects.get(id=user_id)
            except User.DoesNotExist:
                return Response({
                    "message": "User not found or deleted."
                }, status=status.HTTP_401_UNAUTHORIZED)

            if not user.is_active:
                return Response({
                    "message": "User is deactivated."
                }, status=status.HTTP_401_UNAUTHORIZED)

        except TokenError as e:
            raise InvalidToken(e.args[0])

        return Response(serializer.validated_data, status=status.HTTP_200_OK)


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    @logout_schema
    def post(self, request):
        try:
            refresh_token = request.data.get("refresh")
            if not refresh_token:
                return Response({"error": "Refresh token is required."}, status=status.HTTP_400_BAD_REQUEST)
            token = RefreshToken(refresh_token)
            token.blacklist()

            return Response({"message": "Logged out successfully."}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({"error": "Invalid or expired token."}, status=status.HTTP_400_BAD_REQUEST)


class ChangePasswordAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @change_password_schema
    def post(self, request):
        user = request.user
        current_password = request.data.get('current_password')
        new_password = request.data.get('new_password')
        confirm_password = request.data.get('confirm_password')

        if not all([current_password, new_password, confirm_password]):
            return Response({"error": "All fields are required."}, status=status.HTTP_400_BAD_REQUEST)

        if not user.check_password(current_password):
            return Response({"error": "Current password is incorrect."}, status=status.HTTP_400_BAD_REQUEST)

        if new_password != confirm_password:
            return Response({"error": "New passwords do not match."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            validate_password(new_password, user=user)
        except ValidationError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        user.set_password(new_password)
        user.save()

        return Response({"message": "Password changed successfully."}, status=status.HTTP_200_OK)


class ForgotPasswordAPIView(APIView):
    @forgot_password_schema
    def post(self, request):
        serializer = ForgotPasswordSerializer(data=request.data)
        if serializer.is_valid():
            email = serializer.validated_data['email']
            user = User.objects.get(email=email)
            serializer.send_reset_email(user)
            return Response({"message": "Password reset link sent to your email."}, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ResetPasswordAPIView(APIView):
    @reset_password_schema
    def post(self, request):
        serializer = ResetPasswordSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message": "Password reset successfully."}, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class GroupListCreateAPIView(APIView):
    permission_classes = [IsAuthenticated, HasDynamicPermission]

    @group_list_create_schema_get
    def get(self, request):
        groups = Group.objects.all()
        search = request.query_params.get("search")
        if search:
            groups = groups.filter(name__icontains=search)

        # 🔎 Filter by status (from GroupProfile)
        status_filter = request.query_params.get("status")
        if status_filter:
            groups = groups.filter(profile__status__iexact=status_filter)

        serializer = GroupSerializer(groups, many=True)
        return standard_response(
            message="Groups fetched successfully",
            data=serializer.data,
            status_code=status.HTTP_200_OK
        )

    @group_list_create_schema_post
    def post(self, request):
        serializer = GroupSerializer(data=request.data)
        if serializer.is_valid():
            group = serializer.save()
            return standard_response(
                message="Group created successfully",
                data=GroupSerializer(group).data,
                status_code=status.HTTP_201_CREATED
            )
        return standard_response(
            message="error",
            errors=serializer.errors,
            status_code=status.HTTP_400_BAD_REQUEST
        )


class GroupDetailAPIView(APIView):
    permission_classes = [IsAuthenticated, HasDynamicPermission]

    @group_detail_schema_get
    def get(self, request, pk):
        try:
            profile = GroupProfile.objects.get(id=pk)
            group = profile.group
        except GroupProfile.DoesNotExist:
            return standard_response(
                message="Group not found",
                status_code=status.HTTP_404_NOT_FOUND
            )
        serializer = GroupSerializer(group)
        return standard_response(
            message="Group fetched successfully",
            data=serializer.data,
            status_code=status.HTTP_200_OK
        )

    @group_detail_schema_put
    def put(self, request, pk):
        try:
            profile = GroupProfile.objects.get(id=pk)
            group = profile.group
        except GroupProfile.DoesNotExist:
            return standard_response(
                message="Group not found",
                status_code=status.HTTP_404_NOT_FOUND
            )

        serializer = GroupSerializer(group, data=request.data, partial=True)
        if serializer.is_valid():
            group = serializer.save()
            return standard_response(
                message="Group updated successfully",
                data=GroupSerializer(group).data,
                status_code=status.HTTP_200_OK
            )
        return standard_response(
            message="error",
            errors=serializer.errors,
            status_code=status.HTTP_400_BAD_REQUEST
        )

    @group_detail_schema_delete
    def delete(self, request, pk):
        try:
            profile = GroupProfile.objects.get(id=pk)
            group = profile.group
        except GroupProfile.DoesNotExist:
            return standard_response(
                message="Group not found",
                status_code=status.HTTP_404_NOT_FOUND
            )

        group.delete()
        return standard_response(
            message="Group deleted successfully",
            status_code=status.HTTP_200_OK
        )


class GroupWithPermissionsAPIView(APIView):
    permission_classes = [IsAuthenticated, HasDynamicPermission]

    def get(self, request, pk):
        try:
            profile = GroupProfile.objects.get(id=pk)
            group = profile.group
        except GroupProfile.DoesNotExist:
            return standard_response(
                message="Group not found",
                status_code=status.HTTP_404_NOT_FOUND
            )

        serializer = GroupWithPermissionsSerializer(group)
        return standard_response(
            message="Group with permissions fetched successfully",
            data=serializer.data,
            status_code=status.HTTP_200_OK
        )


class BulkAssignModulePermissionAPIView(APIView):
    permission_classes = [IsAuthenticated, HasDynamicPermission]

    queryset = ModulePermission.objects.all()
    serializer_class = ModulePermissionSerializer

    """
    Bulk assign or update permissions for a group.
    """

    @bulk_assign_permissions_schema
    def post(self, request):
        serializer = BulkAssignSerializer(data=request.data)
        if not serializer.is_valid():
            return standard_response(
                message="error",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST
            )

        group_profile_id = serializer.validated_data["group"]
        permissions = serializer.validated_data["permissions"]

        try:
            profile = GroupProfile.objects.get(id=group_profile_id)
            group = profile.group
        except GroupProfile.DoesNotExist:
            return standard_response(
                message="Group not found",
                status_code=status.HTTP_404_NOT_FOUND
            )

        result = []
        for perm_data in permissions:
            obj, _ = ModulePermission.objects.update_or_create(
                group=group,
                model_name=perm_data["model_name"],
                defaults={
                    "can_create": perm_data.get("can_create", False),
                    "can_read": perm_data.get("can_read", False),
                    "can_update": perm_data.get("can_update", False),
                    "can_delete": perm_data.get("can_delete", False),
                },
            )
            result.append(self.serializer_class(obj).data)

        return standard_response(
            message="Permissions assigned successfully",
            data=result,
            status_code=status.HTTP_200_OK
        )


class BulkRemoveModulePermissionAPIView(APIView):
    permission_classes = [IsAuthenticated]

    """
    Bulk remove module permissions from a group.
    """

    @bulk_remove_permissions_schema
    def delete(self, request):
        serializer = BulkRemoveSerializer(data=request.data)
        if not serializer.is_valid():
            return standard_response(
                message="error",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST
            )

        group_profile_id = serializer.validated_data["group"]
        model_names = serializer.validated_data["models"]

        try:
            profile = GroupProfile.objects.get(id=group_profile_id)
            group = profile.group
        except GroupProfile.DoesNotExist:
            return standard_response(
                message="Group not found",
                status_code=status.HTTP_404_NOT_FOUND
            )

        deleted_count, _ = ModulePermission.objects.filter(
            group=group, model_name__in=model_names
        ).delete()

        return standard_response(
            message=f"{deleted_count} permissions removed successfully",
            status_code=status.HTTP_200_OK
        )


class UserListCreateAPIView(APIView):
    permission_classes = [IsAuthenticated, HasDynamicPermission]

    queryset = User.objects.all()
    serializer_class = UserSerializer

    @user_list_schema_get
    def get(self, request):
        queryset = self.queryset

        # Search & filter
        search = request.query_params.get("search")
        status_filter = request.query_params.get("status")

        if search:
            queryset = queryset.filter(
                Q(user_code__icontains=search) |
                Q(first_name__icontains=search) |
                Q(last_name__icontains=search) |
                Q(email__icontains=search)
            )
        if status_filter:
            queryset = queryset.filter(status__iexact=status_filter)

        serializer = self.serializer_class(queryset, many=True)
        paginated = paginate_data(request, serializer.data)
        return standard_response("Users fetched successfully", data=paginated)

    @user_list_schema_post
    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return standard_response(
                "User created successfully",
                data=serializer.data,
                status_code=status.HTTP_201_CREATED
            )
        return standard_response(
            "Validation error",
            errors=serializer.errors,
            status_code=status.HTTP_400_BAD_REQUEST
        )


class UserRetrieveUpdateDeleteAPIView(APIView):
    permission_classes = [IsAuthenticated, HasDynamicPermission]

    queryset = User.objects.all()
    serializer_class = UserSerializer

    @user_detail_schema_get
    def get(self, request, user_id):
        try:
            user = self.queryset.get(id=user_id)
        except User.DoesNotExist:
            return standard_response("User not found", status_code=status.HTTP_404_NOT_FOUND)

        serializer = self.serializer_class(user)
        return standard_response("User fetched successfully", data=serializer.data)

    @user_detail_schema_patch
    def patch(self, request, user_id):
        try:
            user = self.queryset.get(id=user_id)
        except User.DoesNotExist:
            return standard_response("User not found", status_code=status.HTTP_404_NOT_FOUND)

        serializer = self.serializer_class(user, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return standard_response("User partially updated successfully", data=serializer.data)

        return standard_response("Validation error", errors=serializer.errors,
                                 status_code=status.HTTP_400_BAD_REQUEST)

    @user_detail_schema_delete
    def delete(self, request, user_id):
        try:
            user = self.queryset.get(id=user_id)
        except User.DoesNotExist:
            return standard_response("User not found", status_code=status.HTTP_404_NOT_FOUND)

        user.delete()
        return standard_response("User deleted successfully", status_code=status.HTTP_204_NO_CONTENT)


class LocationListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @location_list_schema_get
    def get(self, request):
        queryset = Location.objects.all()
        serializer = LocationSerializer(queryset, many=True)
        return standard_response(
            message="Locations fetched successfully",
            data=serializer.data
        )


class UpdateProfilePicView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    @edit_profile_picture
    def patch(self, request):
        user = request.user
        serializer = EditProfilePicSerializer(user, data=request.data, partial=True)

        if serializer.is_valid():
            serializer.save()
            return standard_response(
                message="Profile picture updated successfully",
                data={"profile_pic": user.profile_pic.url if user.profile_pic else None},
                status_code=status.HTTP_200_OK
            )

        return standard_response(
            message="Validation failed",
            errors=serializer.errors,
            status_code=status.HTTP_400_BAD_REQUEST
        )


class MaterialPricingListCreateAPIView(APIView):
    permission_classes = [IsAuthenticated, HasDynamicPermission]

    @list_material_pricing
    def get(self, request):
        """List all MaterialPricings"""
        materials = MaterialPricing.objects.all().order_by("-created_at")
        serializer = MaterialPricingSerializer(materials, many=True)
        return standard_response(
            message="MaterialPricings retrieved successfully",
            data=serializer.data,
            status_code=status.HTTP_200_OK
        )

    @create_material_pricing
    def post(self, request):
        """Create MaterialPricing"""
        serializer = MaterialPricingSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(created_by=request.user, updated_by=request.user)
            return standard_response(
                message="MaterialPricing created successfully",
                data=serializer.data,
                status_code=status.HTTP_201_CREATED
            )
        return standard_response(
            message="Validation error",
            errors=serializer.errors,
            status_code=status.HTTP_400_BAD_REQUEST
        )


class MaterialPricingDetailAPIView(APIView):
    permission_classes = [IsAuthenticated, HasDynamicPermission]

    @retrieve_material_pricing
    def get(self, request, id):
        material = MaterialPricing.objects.filter(id=id).first()
        if not material:
            return standard_response(
                message="MaterialPricing not found",
                status_code=status.HTTP_404_NOT_FOUND
            )
        serializer = MaterialPricingSerializer(material)
        return standard_response(
            message="MaterialPricing retrieved successfully",
            data=serializer.data,
            status_code=status.HTTP_200_OK
        )

    @update_material_pricing
    def put(self, request, id):
        material = MaterialPricing.objects.filter(id=id).first()
        if not material:
            return standard_response(
                message="MaterialPricing not found",
                status_code=status.HTTP_404_NOT_FOUND
            )
        serializer = MaterialPricingSerializer(material, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save(updated_by=request.user)
            return standard_response(
                message="MaterialPricing updated successfully",
                data=serializer.data,
                status_code=status.HTTP_200_OK
            )
        return standard_response(
            message="Validation error",
            errors=serializer.errors,
            status_code=status.HTTP_400_BAD_REQUEST
        )

    @delete_material_pricing
    def delete(self, request, id):
        material = MaterialPricing.objects.filter(id=id).first()
        if not material:
            return standard_response(
                message="MaterialPricing not found",
                status_code=status.HTTP_404_NOT_FOUND
            )
        material.delete()
        return standard_response(
            message="MaterialPricing deleted successfully",
            status_code=status.HTTP_204_NO_CONTENT
        )

