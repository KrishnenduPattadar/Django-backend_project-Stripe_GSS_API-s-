from datetime import datetime

import jwt
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from jwt import ExpiredSignatureError, InvalidTokenError
from rest_framework import authentication, exceptions

from .models import Customer
from decimal import Decimal


def try_compute_stl_metrics(file_obj):
    """Best-effort compute STL volume (cm^3) and bounding box (mm).
    Uses numpy-stl if available; returns dict or None on failure.
    """
    try:
        from stl import mesh  # numpy-stl
        import numpy as np
    except Exception:
        return None

    try:
        # Ensure we have bytes
        pos = None
        try:
            pos = file_obj.tell()
        except Exception:
            pos = None
        data = file_obj.read()
        if pos is not None:
            try:
                file_obj.seek(pos)
            except Exception:
                pass

        # Load mesh from bytes via numpy-stl's from_file requires path; fallback to temp file
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".stl") as tmp:
            tmp.write(data)
            tmp.flush()
            m = mesh.Mesh.from_file(tmp.name)

        minx, maxx = np.min(m.x), np.max(m.x)
        miny, maxy = np.min(m.y), np.max(m.y)
        minz, maxz = np.min(m.z), np.max(m.z)

        # numpy-stl units follow STL units; assume mm
        bbox_x_mm = float(maxx - minx)
        bbox_y_mm = float(maxy - miny)
        bbox_z_mm = float(maxz - minz)

        volume_mm3, _, _ = m.get_mass_properties()
        volume_cm3 = float(volume_mm3) / 1000.0  # 1 cm^3 = 1000 mm^3

        return {
            "volume_cm3": Decimal(f"{volume_cm3:.3f}"),
            "bbox_x_mm": Decimal(f"{bbox_x_mm:.2f}"),
            "bbox_y_mm": Decimal(f"{bbox_y_mm:.2f}"),
            "bbox_z_mm": Decimal(f"{bbox_z_mm:.2f}"),
        }
    except Exception:
        return None


def classify_size_from_bbox(bx_mm: Decimal|float|int, by_mm: Decimal|float|int, bz_mm: Decimal|float|int) -> str:
    """Classify S/M/L by max bounding dimension.
    Defaults: S<=150mm, M<=280mm, else L (tuned to HP MJF bed 356x280x356).
    """
    try:
        m = max(float(bx_mm or 0), float(by_mm or 0), float(bz_mm or 0))
    except Exception:
        m = 0.0
    if m <= 150:
        return "S"
    if m <= 280:
        return "M"
    return "L"


def send_otp_email(email, otp_code, username=None, template_name="send_otp.html"):
    """
    Send an OTP email using an HTML template.

    Args:
        email (str): Recipient email address
        otp_code (str): OTP code to include in email
        username (str, optional): Customer name to show in email
        template_name (str): HTML template file name (send_otp.html or resend_otp.html)
    """
    # Default username if not provided
    if not username:
        username = email.split("@")[0]

    # Render HTML template with context
    html_content = render_to_string(template_name, {
        "username": username,
        "code": otp_code,
        "expiry_time": 5  # OTP validity in minutes
    })

    subject = "Your OTP Code - 3d-hub"
    from_email = settings.DEFAULT_FROM_EMAIL
    recipient_list = [email]

    msg = EmailMultiAlternatives(subject, "", from_email, recipient_list)
    msg.attach_alternative(html_content, "text/html")
    msg.send()


def generate_customer_tokens(customer):
    now = datetime.utcnow()
    access_payload = {
        "user_type": "customer",  # 🔑 so you can distinguish in auth
        "customer_id": str(customer.id),
        "email": customer.email,
        "token_type": "access",
        "exp": now + settings.SIMPLE_JWT["ACCESS_TOKEN_LIFETIME"]
    }
    refresh_payload = {
        "user_type": "customer",
        "customer_id": str(customer.id),
        "email": customer.email,
        "token_type": "refresh",
        "exp": now + settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"]
    }

    access_token = jwt.encode(access_payload, settings.SECRET_KEY, algorithm="HS256")
    refresh_token = jwt.encode(refresh_payload, settings.SECRET_KEY, algorithm="HS256")

    return {"access": access_token, "refresh": refresh_token}


def decode_customer_jwt(token):
    """
    Decode a JWT token and return its payload if valid.
    """
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        return {
            "customer_id": payload.get("customer_id"),
            "email": payload.get("email"),
            "user_type": payload.get("user_type"),
            "token_type": payload.get("token_type")
        }
    except ExpiredSignatureError:
        return {"error": "Token expired"}
    except InvalidTokenError:
        return {"error": "Invalid token"}


class CustomerJWTAuthentication(authentication.BaseAuthentication):
    """
    Authenticate requests using manually generated JWT for Customer.
    """

    def authenticate(self, request):
        auth_header = request.headers.get("Authorization")
        if not auth_header:
            return None  # DRF will treat as unauthenticated

        try:
            token_type, token = auth_header.split(" ")
        except ValueError:
            raise exceptions.AuthenticationFailed("Invalid token header format.")

        if token_type.lower() != "bearer":
            raise exceptions.AuthenticationFailed("Invalid token prefix. Use 'Bearer'.")

        payload = decode_customer_jwt(token)
        if not payload or payload.get("error"):
            raise exceptions.AuthenticationFailed(payload.get("error", "Invalid token."))

        customer_id = payload.get("customer_id")
        if not customer_id:
            raise exceptions.AuthenticationFailed("Token does not contain customer_id.")

        try:
            customer = Customer.objects.get(id=customer_id)
        except Customer.DoesNotExist:
            raise exceptions.AuthenticationFailed("Customer not found.")

        return (customer, token)  # request.user = customer, request.auth = token


def format_file_size(size_in_bytes: int) -> str:
    """
    Convert file size (in bytes) to human-readable format (KB, MB, GB).
    """
    size_in_kb = size_in_bytes / 1024
    if size_in_kb < 1024:
        return f"{round(size_in_kb, 2)} KB"
    elif size_in_kb < 1024 * 1024:
        return f"{round(size_in_kb / 1024, 2)} MB"
    else:
        return f"{round(size_in_kb / (1024 * 1024), 2)} GB"

