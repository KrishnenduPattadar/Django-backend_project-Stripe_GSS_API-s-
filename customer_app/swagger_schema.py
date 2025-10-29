# ----------------- OTP SCHEMAS -----------------
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status

from customer_app.serializer import STLFileSerializer, CustomerAddressSerializer, CustomerProfileUpdateSerializer, \
    CustomerProfileSerializer

# send and verify Otp
customer_otp_schema = swagger_auto_schema(
    operation_summary="Send and Verify OTP for Customer",
    operation_description="""
    Combined API:
    1. If only `email` is provided, an OTP is sent to the email.  
    2. If `email` + `otp_code` is provided, the OTP is verified and JWT tokens are returned.
    """,
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        properties={
            "email": openapi.Schema(type=openapi.TYPE_STRING, description="Customer email"),
            "otp": openapi.Schema(type=openapi.TYPE_STRING, description="OTP (optional, for verification)")
        },
        required=["email"],
    ),
    responses={
        200: openapi.Response(
            description="Success response",
            examples={
                "application/json": {
                    "status": 200,
                    "message": "OTP verified successfully.",
                    "data": {
                        "customer": {
                            "id": "uuid",
                            "customer_code": "CUS20250000001",
                            "name": "raiyan",
                            "email": "raiyan@example.com",
                            "phone": None,
                            "alternate_phone": None,
                            "created_at": "2025-08-21T10:00:00Z",
                            "updated_at": "2025-08-21T10:00:00Z"
                        },
                        "access_token": "jwt_access_token_here",
                        "refresh_token": "jwt_refresh_token_here"
                    }
                }
            }
        ),
        400: openapi.Response(description="Validation error or OTP invalid/expired"),
        404: openapi.Response(description="Customer not found"),
        503: openapi.Response(description="Could not create customer at the moment")
    }
)

# Resend OTP Schema
resend_otp_schema = swagger_auto_schema(
    operation_summary="Resend OTP",
    operation_description="Resends a new OTP to the provided email address. "
                          "Customer must already exist.",
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        properties={
            'email': openapi.Schema(type=openapi.TYPE_STRING, description='Customer email'),
        },
        required=['email']
    ),
    responses={
        200: openapi.Response(description="OTP resent successfully."),
        400: openapi.Response(description="Validation error."),
        404: openapi.Response(description="Customer not found."),
    },
)

stl_file_upload_schema = swagger_auto_schema(
    operation_summary="Upload STL files",
    operation_description=(
        "Allows an authenticated customer to upload single or multiple STL files.\n\n"
        "Validations:\n"
        "- Supported format: STL\n"
        "- Maximum 10 files per request\n"
        "- Maximum 500MB per file"
    ),
    manual_parameters=[
        openapi.Parameter(
            name="files",
            in_=openapi.IN_FORM,
            type=openapi.TYPE_FILE,
            description="STL files to upload (send multiple files with the same field name: files)",
            required=True,
            collectionFormat="multi"
        )
    ],
    responses={
        200: openapi.Response(
            description="Files uploaded successfully.",
            examples={
                "application/json": {
                    "status": 200,
                    "message": "Files uploaded successfully.",
                    "data": {
                        "uploaded_files": [
                            {
                                "id": "uuid1",
                                "file_name": "example1.stl",
                                "file_size": 123456,
                                "file_size_human": "120.56 KB"
                            },
                            {
                                "id": "uuid2",
                                "file_name": "example2.stl",
                                "file_size": 2345678,
                                "file_size_human": "2.24 MB"
                            }
                        ]
                    }
                }
            }
        ),
        400: openapi.Response(
            description="Validation errors or too many files.",
            examples={
                "application/json": {
                    "status": 400,
                    "message": "Some files failed validation.",
                    "data": {
                        "uploaded": [
                            {
                                "id": "uuid1",
                                "file_name": "example1.stl",
                                "file_size": 123456,
                                "file_size_human": "120.56 KB"
                            }
                        ],
                        "errors": [
                            {"example2.stl": {"file": ["Unsupported file format."]}}
                        ]
                    }
                }
            }
        ),
        401: openapi.Response(
            description="Unauthorized. Missing or invalid JWT token.",
            examples={
                "application/json": {
                    "status": 401,
                    "message": "Invalid or missing token."
                }
            }
        ),
        404: openapi.Response(
            description="Customer not found.",
            examples={
                "application/json": {
                    "status": 404,
                    "message": "Customer not found."
                }
            }
        )
    }
)

latest_uploaded_stl = swagger_auto_schema(
    operation_summary="Get latest uploaded STL files",
    operation_description=(
        "Retrieves only the files from the latest batch uploaded by the customer. \n\n"
        "- If multiple files were uploaded together, they share the same `upload_batch_id`. \n"
        "- Example: If user uploaded 6 files at 1AM → only those 6 will show. \n"
        "- If user uploaded 2 files at 2AM → only those 2 will show."
    ),
    responses={
        200: openapi.Response(
            description="Latest uploaded files retrieved successfully",
            examples={
                "application/json": {
                    "status": 200,
                    "message": "Latest uploaded files retrieved.",
                    "data": [
                        {
                            "id": "7f464e83-413c-4d55-a288-fc9afb19a794",
                            "file_name": "gearbox.stl",
                            "file_size": 204800,
                            "file_size_format": "200.0 KB"
                        },
                        {
                            "id": "8d91c290-fc5b-42a0-9fa6-6aef3b4d82bb",
                            "file_name": "cover.stl",
                            "file_size": 512000,
                            "file_size_format": "500.0 KB"
                        }
                    ]
                }
            }
        ),
        401: "Unauthorized - JWT missing/invalid",
    },
)

get_stl_files = swagger_auto_schema(
    operation_summary="List STL files with quotes",
    operation_description="""
        This API retrieves all STL files uploaded by the authenticated customer.  
        - If an STL file does not have a Quote, one will be created automatically.  
        - By default, the **first Material** and **first Unit** are selected.  
        - If none are available, values are set as `null`.  
        """,
    responses={200: STLFileSerializer(many=True)},
)

update_stl_quote = swagger_auto_schema(
    operation_summary="Update Quote for STL File",
    operation_description="Update material, unit, and quantity of an existing Quote linked to an STL file.",
    manual_parameters=[
        openapi.Parameter(
            "stl_file_id",
            openapi.IN_PATH,
            description="UUID of the STL file",
            type=openapi.TYPE_STRING,
            required=True
        ),
    ],
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=["material_id", "unit_id", "quantity"],
        properties={
            "material_id": openapi.Schema(type=openapi.TYPE_STRING, description="UUID of the material"),
            "unit_id": openapi.Schema(type=openapi.TYPE_STRING, description="UUID of the unit"),
            "quantity": openapi.Schema(type=openapi.TYPE_INTEGER, description="Quantity to be updated"),
        },
        example={
            "material_id": "uuid-of-material",
            "unit_id": "uuid-of-unit",
            "quantity": 20
        }
    ),
    responses={
        200: openapi.Response(
            description="Quote updated successfully",
            examples={
                "application/json": {
                    "status": 200,
                    "message": "Quote updated successfully.",
                    "data": {
                        "stl_file_id": "uuid-of-stl",
                        "material": "PLA Plastic",
                        "unit": "Gram",
                        "quantity": 20,
                        "unit_price": 5.0,
                        "total_price": 100.0
                    }
                }
            }
        ),
        400: "Bad Request",
        404: "STL file / Material / Unit / Quote not found",
    },
)

list_materials_units = swagger_auto_schema(
    operation_description="Get all materials with pricing and units",
    manual_parameters=[
        openapi.Parameter(
            "page", openapi.IN_QUERY,
            description="Page number (default=1). Use with page_size.",
            type=openapi.TYPE_INTEGER
        ),
        openapi.Parameter(
            "page_size", openapi.IN_QUERY,
            description="Items per page (integer or 'all'). Default='all'",
            type=openapi.TYPE_STRING
        )
    ],
    responses={
        200: openapi.Response(
            description="Paginated materials with pricing",
            examples={
                "application/json": {
                    "status": 200,
                    "message": "Materials with pricing fetched successfully",
                    "data": {
                        "page": 1,
                        "page_size": 3,
                        "total_items": 3,
                        "total_pages": 1,
                        "showing_entries": "Showing 1 to 3 of 3 entries",
                        "data": [
                            {
                                "id": "1",
                                "name": "Steel",
                                "pricing": [
                                    {
                                        "id": "11",
                                        "unit": {"id": "u1", "name": "kg"},
                                        "cost": 50.0
                                    }
                                ]
                            },
                            {
                                "id": "2",
                                "name": "Cement",
                                "pricing": [
                                    {
                                        "id": "12",
                                        "unit": {"id": "u2", "name": "bag"},
                                        "cost": 320.0
                                    }
                                ]
                            }
                        ]
                    }
                }
            }
        )
    }
)

cart_summary = swagger_auto_schema(
    operation_summary="Cart Summary",
    operation_description="Retrieve latest STL batch with subtotal, shipping, and grand total.",
    responses={
        status.HTTP_200_OK: openapi.Response(
            description="Cart summary retrieved successfully",
            examples={
                "application/json": {
                    "status": 200,
                    "message": "Cart summary retrieved successfully",
                    "data": {
                        "stl_files": [
                            {
                                "id": "uuid",
                                "file_name": "example.stl",
                                "file_size": 123456,
                                "file_size_format": "120.56 KB",
                                "uploaded_at": "2025-08-25T10:00:00Z",
                                "material_name": "PLA",
                                "unit_name": "piece",
                                "quantity": 2,
                                "unit_price": "100.00",
                                "total_price": "200.00"
                            }
                        ],
                        "order_summary": {
                            "total_items": 1,
                            "total_quantity": 2,
                            "subtotal": "200.00",
                            "shipping_price": "0.00",
                            "grand_total": "200.00"
                        }
                    }
                }
            },
        )
    }
)

customer_address = swagger_auto_schema(
    operation_description="Add a new customer address",
    request_body=CustomerAddressSerializer,
    responses={
        200: openapi.Response(
            description="Address saved successfully",
            schema=CustomerAddressSerializer
        ),
        400: "Validation error"
    }
)

get_customer_profile = swagger_auto_schema(
    operation_description="Get customer profile with addresses",
    responses={
        200: openapi.Response(
            description="Customer profile retrieved successfully",
            schema=CustomerAddressSerializer(many=True)  # or custom serializer if you wrap email/name
        ),
        401: "Unauthorized"
    }
)
update_customer_profile = swagger_auto_schema(
    operation_description="Update customer profile and addresses",
    request_body=CustomerProfileUpdateSerializer,
    responses={
        200: openapi.Response(
            description="Profile updated successfully",
            schema=openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    "message": openapi.Schema(type=openapi.TYPE_STRING)
                }
            )
        ),
        400: "Validation error",
        401: "Unauthorized"
    }
)

list_customer_address = swagger_auto_schema(
    operation_description="Retrieve all saved addresses for the authenticated customer.",
    responses={
        200: openapi.Response(
            description="Addresses retrieved successfully",
            schema=CustomerProfileSerializer(many=True)
        ),
        401: "Unauthorized",
    },
    tags=["Customer Address"]
)

create_customer_address = swagger_auto_schema(
    operation_description="Add a new customer address.",
    request_body=CustomerProfileSerializer,
    responses={
        201: openapi.Response(
            description="Address added successfully",
            schema=CustomerProfileSerializer()
        ),
        400: "Invalid address data",
        401: "Unauthorized",
    },
    tags=["Customer Address"]
)

update_customer_address = swagger_auto_schema(
    operation_description="Update an existing customer address.",
    request_body=CustomerProfileSerializer,
    responses={
        200: openapi.Response(
            description="Address updated successfully",
            schema=CustomerProfileSerializer()
        ),
        400: "Invalid data",
        401: "Unauthorized",
        404: "Address not found",
    },
    tags=["Customer Address"]
)

delete_customer_address = swagger_auto_schema(
    operation_description="Delete an existing customer address.",
    responses={
        204: "Address deleted successfully",
        401: "Unauthorized",
        404: "Address not found",
    },
    tags=["Customer Address"]
)
