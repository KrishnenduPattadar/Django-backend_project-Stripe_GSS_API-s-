from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema

from admin_app.serializers import LocationSerializer, MaterialPricingSerializer

# LogoutView Schema
logout_schema = swagger_auto_schema(
    operation_summary="Log out a user",
    operation_description="Logs out the user by blacklisting the provided refresh token.",
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        properties={
            'refresh': openapi.Schema(type=openapi.TYPE_STRING, description='Refresh token')
        },
        required=['refresh']
    ),
    responses={
        200: openapi.Response(description="Success message"),
        400: openapi.Response(description="Error message"),
    },
)

# ChangePasswordAPIView Schema
change_password_schema = swagger_auto_schema(
    operation_summary="Change user password",
    operation_description="Allows authenticated users to change their password.",
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        properties={
            'current_password': openapi.Schema(type=openapi.TYPE_STRING, description='Current password'),
            'new_password': openapi.Schema(type=openapi.TYPE_STRING, description='New password'),
            'confirm_password': openapi.Schema(type=openapi.TYPE_STRING, description='Confirm new password'),
        },
        required=['current_password', 'new_password', 'confirm_password']
    ),
    responses={
        200: openapi.Response(description="Password changed successfully."),
        400: openapi.Response(description="Error message"),
    },
)

# ForgotPasswordAPIView Schema
forgot_password_schema = swagger_auto_schema(
    operation_summary="Forgot password",
    operation_description="Send a password reset link to the provided email address.",
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        properties={
            'email': openapi.Schema(type=openapi.TYPE_STRING, description='User email address'),
        },
        required=['email']
    ),
    responses={
        200: openapi.Response(description="Password reset link sent."),
        400: openapi.Response(description="Validation error."),
    },
)

# ResetPasswordAPIView Schema
reset_password_schema = swagger_auto_schema(
    operation_summary="Reset password",
    operation_description="Reset the password using a token and UID.",
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        properties={
            'uid': openapi.Schema(type=openapi.TYPE_STRING, description='Base64 encoded user ID'),
            'token': openapi.Schema(type=openapi.TYPE_STRING, description='Password reset token'),
            'new_password': openapi.Schema(type=openapi.TYPE_STRING, description='New password'),
            'confirm_password': openapi.Schema(type=openapi.TYPE_STRING, description='Confirm new password'),
        },
        required=['uid', 'token', 'new_password', 'confirm_password']
    ),
    responses={
        200: openapi.Response(description="Password reset successfully."),
        400: openapi.Response(description="Validation error."),
    },
)

group_list_create_schema_get = swagger_auto_schema(
    operation_summary="List all groups",
    operation_description="Retrieve a list of groups with optional search and status filter.",
    manual_parameters=[
        openapi.Parameter(
            name="search",
            in_=openapi.IN_QUERY,
            type=openapi.TYPE_STRING,
            description="Search groups by name (case-insensitive).",
        ),
        openapi.Parameter(
            name="status",
            in_=openapi.IN_QUERY,
            type=openapi.TYPE_STRING,
            description="Filter groups by status (e.g., Active / Inactive).",
        ),
    ],
    responses={
        200: openapi.Response(
            description="List of groups",
            examples={
                "application/json": {
                    "message": "Groups fetched successfully",
                    "data": [
                        {"id": 1, "name": "Admin", "status": "Active"},
                        {"id": 2, "name": "Editor", "status": "Inactive"},
                    ],
                    "status_code": 200,
                }
            },
        ),
    },
)

group_list_create_schema_post = swagger_auto_schema(
    operation_summary="Create a new group",
    operation_description="Create a new group along with its profile status.",
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        properties={
            "name": openapi.Schema(type=openapi.TYPE_STRING, description="Group name"),
            "status": openapi.Schema(type=openapi.TYPE_STRING, description="Group status (Active/Inactive)"),
        },
        required=["name"],
    ),
    responses={
        201: openapi.Response(
            description="Group created successfully",
            examples={
                "application/json": {"uuid": 3, "name": "Managers", "status": "Active"}
            },
        ),
        400: openapi.Response(description="Validation error"),
    },
)

# Schema for GroupDetailAPIView
group_detail_schema_get = swagger_auto_schema(
    operation_summary="Retrieve group details",
    operation_description="Retrieve details of a group by UUID.",
    responses={
        200: openapi.Response(
            description="Group details",
            examples={
                "application/json": {"uuid": 1, "name": "Admin", "status": "Active"}
            },
        ),
        404: openapi.Response(description="Group not found"),
    },
)

group_detail_schema_put = swagger_auto_schema(
    operation_summary="Update a group",
    operation_description="Update a group’s name or status.",
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        properties={
            "name": openapi.Schema(type=openapi.TYPE_STRING, description="Updated group name"),
            "status": openapi.Schema(type=openapi.TYPE_STRING, description="Updated group status (Active/Inactive)"),
        },
    ),
    responses={
        200: openapi.Response(
            description="Group updated successfully",
            examples={
                "application/json": {"uuid": 1, "name": "Updated Group", "status": "Inactive"}
            },
        ),
        400: openapi.Response(description="Validation error"),
        404: openapi.Response(description="Group not found"),
    },
)

group_detail_schema_delete = swagger_auto_schema(
    operation_summary="Delete a group",
    operation_description="Delete a group by its UUID.",
    responses={
        204: openapi.Response(description="Group deleted successfully"),
        404: openapi.Response(description="Group not found"),
    },
)

bulk_assign_permissions_schema = swagger_auto_schema(
    operation_summary="Bulk assign/update module permissions",
    operation_description="Assign or update multiple module permissions for a group in a single request.",
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        properties={
            "group": openapi.Schema(
                type=openapi.TYPE_STRING,
                format="uuid",
                description="UUID of the group"
            ),
            "permissions": openapi.Schema(
                type=openapi.TYPE_ARRAY,
                items=openapi.Items(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        "model_name": openapi.Schema(
                            type=openapi.TYPE_STRING,
                            description="Model name (e.g. 'PricingAndMaterial')"
                        ),
                        "can_create": openapi.Schema(type=openapi.TYPE_BOOLEAN, description="Create permission"),
                        "can_read": openapi.Schema(type=openapi.TYPE_BOOLEAN, description="Read permission"),
                        "can_update": openapi.Schema(type=openapi.TYPE_BOOLEAN, description="Update permission"),
                        "can_delete": openapi.Schema(type=openapi.TYPE_BOOLEAN, description="Delete permission"),
                    },
                    required=["model_name"]
                ),
                description="List of module permissions"
            ),
        },
        required=["group", "permissions"]
    ),
    responses={
        200: openapi.Response(
            description="Permissions assigned successfully",
            examples={
                "application/json": {
                    "message": "Permissions assigned successfully",
                    "data": [
                        {
                            "id": "c6897f5b-f500-45dc-9b34-eff458553898",
                            "group": "c6897f5b-f500-45dc-9b34-eff458553898",
                            "model_name": "PricingAndMaterial",
                            "can_create": True,
                            "can_read": True,
                            "can_update": False,
                            "can_delete": False,
                        }
                    ]
                }
            }
        ),
        404: openapi.Response(description="Group not found"),
        400: openapi.Response(description="Validation error"),
    }
)

# Bulk Remove Module Permissions Schema
bulk_remove_permissions_schema = swagger_auto_schema(
    operation_summary="Bulk remove module permissions",
    operation_description="Remove multiple module permissions from a group in a single request.",
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        properties={
            "group": openapi.Schema(
                type=openapi.TYPE_STRING,
                format="uuid",
                description="UUID of the group"
            ),
            "models": openapi.Schema(
                type=openapi.TYPE_ARRAY,
                items=openapi.Items(type=openapi.TYPE_STRING),
                description="List of model names to remove permissions for"
            ),
        },
        required=["group", "models"]
    ),
    responses={
        200: openapi.Response(
            description="Permissions removed successfully",
            examples={
                "application/json": {
                    "message": "2 permissions removed successfully"
                }
            }
        ),
        404: openapi.Response(description="Group not found"),
        400: openapi.Response(description="Validation error"),
    }
)

# -------------------------
# List & Create Users
# -------------------------
user_list_schema_get = swagger_auto_schema(
    operation_summary="List all users",
    operation_description="Retrieve a paginated list of users with optional search and status filter.",
    manual_parameters=[
        openapi.Parameter(
            name="search",
            in_=openapi.IN_QUERY,
            type=openapi.TYPE_STRING,
            description="Search users by user_code, first_name, last_name, or email (case-insensitive).",
        ),
        openapi.Parameter(
            name="status",
            in_=openapi.IN_QUERY,
            type=openapi.TYPE_STRING,
            description="Filter users by status (Active / Inactive).",
        ),
        openapi.Parameter(
            name="page",
            in_=openapi.IN_QUERY,
            type=openapi.TYPE_INTEGER,
            description="Page number for pagination.",
        ),
        openapi.Parameter(
            name="page_size",
            in_=openapi.IN_QUERY,
            type=openapi.TYPE_STRING,
            description='Number of items per page. Use "all" to fetch all users.',
        ),
    ],
    responses={
        200: openapi.Response(
            description="List of users with pagination",
            examples={
                "application/json": {
                    "status": 200,
                    "message": "Users fetched successfully",
                    "data": {
                        "page": 1,
                        "page_size": 10,
                        "total_items": 25,
                        "total_pages": 3,
                        "showing_entries": "Showing 1 to 10 of 25 entries",
                        "data": [
                            {
                                "id": "f47ac10b-58cc-4372-a567-0e02b2c3d479",
                                "user_code": "US001",
                                "first_name": "John",
                                "last_name": "Doe",
                                "email": "john.doe@example.com",
                                "mobile_number": "9876543210",
                                "alternate_mobile_number": "9123456780",
                                "status": "Active",
                                "profile_pic": None,
                                "created_at": "2025-08-19T12:30:45Z",
                                "updated_at": "2025-08-19T13:45:22Z",
                                "group_profile": {
                                    "id": "a1b2c3d4-5678-90ab-cdef-1234567890ab",
                                    "group_name": "Admin",
                                    "status": "Active"
                                },
                                "location": {
                                    "id": "b1c2d3e4-5678-90ab-cdef-0987654321ab",
                                    "city_name": "Mumbai",
                                    "state": "Maharashtra",
                                    "country": "India"
                                }
                            }
                        ]
                    },
                }
            },
        ),
    },
)

user_list_schema_post = swagger_auto_schema(
    operation_summary="Create a new user",
    operation_description="Create a new user along with assigning it to a group profile and location.",
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        properties={
            "user_code": openapi.Schema(type=openapi.TYPE_STRING, description="Unique user code, e.g., US001"),
            "first_name": openapi.Schema(type=openapi.TYPE_STRING, description="First name of the user"),
            "last_name": openapi.Schema(type=openapi.TYPE_STRING, description="Last name of the user"),
            "email": openapi.Schema(type=openapi.TYPE_STRING, description="User email"),
            "mobile_number": openapi.Schema(type=openapi.TYPE_STRING, description="Primary mobile number"),
            "alternate_mobile_number": openapi.Schema(type=openapi.TYPE_STRING, description="Alternate mobile number"),
            "status": openapi.Schema(type=openapi.TYPE_STRING, description="Status (Active / Inactive)"),
            "group_profile_id": openapi.Schema(type=openapi.TYPE_STRING,
                                               description="UUID of the group profile to assign"),
            "location_id": openapi.Schema(type=openapi.TYPE_STRING,
                                          description="UUID of the location (city) to assign",
                                          default=None),
        },
        required=["user_code", "first_name", "last_name", "email", "group_profile_id"],
    ),
    responses={
        201: openapi.Response(
            description="User created successfully",
            examples={
                "application/json": {
                    "status": 201,
                    "message": "User created successfully",
                    "data": {
                        "id": "e2345678-90ab-4cde-1234-567890abcdef",
                        "user_code": "US013",
                        "first_name": "Alice",
                        "last_name": "Wonder",
                        "email": "alice.wonder@example.com",
                        "mobile_number": "9876543219",
                        "alternate_mobile_number": "9123456790",
                        "status": "Active",
                        "created_at": "2025-08-19T14:00:00Z",
                        "updated_at": "2025-08-19T14:00:00Z",
                        "group_profile": {
                            "id": "c3d4e5f6-7890-1abc-def2-345678901abc",
                            "group_name": "Staff",
                            "status": "Active"
                        },
                        "location": {
                            "id": "a1b2c3d4-5678-90ab-cdef-1234567890ab",
                            "city_name": "Mumbai",
                            "state": "Maharashtra",
                            "country": "India"
                        }
                    }
                }
            },
        ),
        400: openapi.Response(description="Validation error"),
    },
)

# -------------------------
# Retrieve / Update / Delete User
# -------------------------
user_detail_schema_get = swagger_auto_schema(
    operation_summary="Retrieve a user",
    operation_description="Fetch a single user by ID.",
    responses={
        200: openapi.Response(description="User fetched successfully"),
        404: openapi.Response(description="User not found"),
    },
)
user_detail_schema_patch = swagger_auto_schema(
    operation_summary="Partial update user",
    operation_description="Update specific fields of a user, including location and group profile.",
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        properties={
            "user_code": openapi.Schema(type=openapi.TYPE_STRING, description="Unique user code, e.g., US001"),
            "first_name": openapi.Schema(type=openapi.TYPE_STRING, description="First name of the user"),
            "last_name": openapi.Schema(type=openapi.TYPE_STRING, description="Last name of the user"),
            "email": openapi.Schema(type=openapi.TYPE_STRING, description="Email address of the user"),
            "mobile_number": openapi.Schema(type=openapi.TYPE_STRING, description="Mobile number (10 digits)"),
            "alternate_mobile_number": openapi.Schema(type=openapi.TYPE_STRING,
                                                      description="Alternate mobile number (10 digits)"),
            "status": openapi.Schema(type=openapi.TYPE_STRING, description="User status (Active or Inactive)"),
            "location_id": openapi.Schema(type=openapi.TYPE_STRING, description="UUID of the location to assign",
                                          default=None),
            "group_profile_id": openapi.Schema(type=openapi.TYPE_STRING,
                                               description="UUID of the group profile to assign", default=None),
        },
        required=[]  # All fields optional for partial update
    ),
    responses={
        200: openapi.Response(description="User partially updated successfully"),
        400: openapi.Response(description="Validation error"),
        404: openapi.Response(description="User not found"),
    },
)

user_detail_schema_delete = swagger_auto_schema(
    operation_summary="Delete a user",
    operation_description="Delete a user by ID.",
    responses={
        204: openapi.Response(description="User deleted successfully"),
        404: openapi.Response(description="User not found"),
    },
)

location_list_schema_get = swagger_auto_schema(
    operation_summary="List all locations",
    operation_description="Retrieve all locations without pagination or filters.",
    responses={
        200: openapi.Response(
            description="List of locations",
            schema=LocationSerializer(many=True)
        )
    }
)
edit_profile_picture = swagger_auto_schema(
    operation_summary="Update profile picture",
    operation_description="Upload and update the user's profile picture.",
    manual_parameters=[
        openapi.Parameter(
            name="profile_pic",
            in_=openapi.IN_FORM,
            type=openapi.TYPE_FILE,
            required=True,
            description="Profile picture file"
        )
    ],
    responses={
        200: openapi.Response("Profile picture updated successfully"),
        400: openapi.Response("Bad Request"),
    }
)

list_material_pricing = swagger_auto_schema(
    operation_summary="List all MaterialPricings",
    operation_description="Retrieve a list of all material pricing entries.",
    responses={200: MaterialPricingSerializer(many=True)}
)

create_material_pricing = swagger_auto_schema(
    operation_summary="Create a new MaterialPricing",
    operation_description="Create a new material pricing entry.",
    request_body=MaterialPricingSerializer,
    responses={
        201: MaterialPricingSerializer,
        400: "Validation error"
    }
)
retrieve_material_pricing = swagger_auto_schema(
    operation_summary="Retrieve MaterialPricing by ID",
    operation_description="Retrieve a single material pricing entry by its UUID.",
    manual_parameters=[
        openapi.Parameter(
            "id", openapi.IN_PATH,
            description="UUID of the MaterialPricing",
            type=openapi.TYPE_STRING,
            format="uuid"
        )
    ],
    responses={200: MaterialPricingSerializer, 404: "MaterialPricing not found"}
)

update_material_pricing = swagger_auto_schema(
    operation_summary="Update MaterialPricing",
    operation_description="Update a material pricing entry by its UUID.",
    manual_parameters=[
        openapi.Parameter(
            "id", openapi.IN_PATH,
            description="UUID of the MaterialPricing",
            type=openapi.TYPE_STRING,
            format="uuid"
        )
    ],
    request_body=MaterialPricingSerializer,
    responses={200: MaterialPricingSerializer, 400: "Validation error", 404: "MaterialPricing not found"}
)

delete_material_pricing = swagger_auto_schema(
    operation_summary="Delete MaterialPricing",
    operation_description="Delete a material pricing entry by its UUID.",
    manual_parameters=[
        openapi.Parameter(
            "id", openapi.IN_PATH,
            description="UUID of the MaterialPricing",
            type=openapi.TYPE_STRING,
            format="uuid"
        )
    ],
    responses={204: "MaterialPricing deleted successfully", 404: "MaterialPricing not found"}
)

