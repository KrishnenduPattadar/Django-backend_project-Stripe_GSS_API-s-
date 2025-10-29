from django.urls import path

from admin_app.views import CustomTokenObtainPairView, CustomTokenRefreshView, LogoutView, ChangePasswordAPIView, \
    ForgotPasswordAPIView, ResetPasswordAPIView, BulkAssignModulePermissionAPIView, BulkRemoveModulePermissionAPIView, \
    GroupListCreateAPIView, GroupDetailAPIView, GroupWithPermissionsAPIView, UserListCreateAPIView, \
    UserRetrieveUpdateDeleteAPIView, LocationListAPIView, UpdateProfilePicView, MaterialPricingDetailAPIView, \
    MaterialPricingListCreateAPIView

urlpatterns = [
    path('login/', CustomTokenObtainPairView.as_view(), name='token-obtain-pair'),
    path('refresh-token/', CustomTokenRefreshView.as_view(), name='token-refresh'),
    path('logout/', LogoutView.as_view(), name='token-logout'),
    path('change-password/', ChangePasswordAPIView.as_view(), name='change-password'),
    path('forgot-password/', ForgotPasswordAPIView.as_view(), name='forgot-password'),
    path('reset-password/', ResetPasswordAPIView.as_view(), name='reset-password'),
    path('profile-edit/', UpdateProfilePicView.as_view(), name='edit-profile'),

    path("groups/", GroupListCreateAPIView.as_view(), name="group-list-create"),
    path("groups/<uuid:pk>/", GroupDetailAPIView.as_view(), name="group-detail"),
    path("view-permission/<uuid:pk>/", GroupWithPermissionsAPIView.as_view(), name="view-group-permission"),

    path("permissions/bulk-assign/", BulkAssignModulePermissionAPIView.as_view(), name="bulk-assign-permissions"),
    path("permissions/bulk-remove/", BulkRemoveModulePermissionAPIView.as_view(), name="bulk-remove-permissions"),

    path('users/', UserListCreateAPIView.as_view(), name='user-list-create'),
    path('users/<uuid:user_id>/', UserRetrieveUpdateDeleteAPIView.as_view(), name='user-detail'),

    path("locations/", LocationListAPIView.as_view(), name="location-list"),

    path("material-pricings/", MaterialPricingListCreateAPIView.as_view(), name="materialpricing-list-create"),
    path("material-pricings/<uuid:id>/", MaterialPricingDetailAPIView.as_view(), name="materialpricing-detail"),

]
