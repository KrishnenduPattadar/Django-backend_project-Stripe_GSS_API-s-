
import json
import requests
from django.conf import settings


#krish Go_Sweet_Spot API integration for courier rates 

# def _base_headers():
#     return {
#         "access_key": settings.GOSWEETSPOT_API_KEY,
#         "site_id": settings.GOSWEETSPOT_SITE_NO,
#         "Content-Type": "application/json",
#         "Accept": "application/json",
#     }


def get_rates(origin_contact, destination_contact, packages, delivery_ref="TEST-REF"):
    url = settings.GOSWEETSPOT_API_URL.rstrip("/") + "/api/rates"

    payload = {
        "deliveryreference": delivery_ref,
        # "origin": origin_contact,
        "destination": destination_contact,
        "packages": packages,
        "issaturdaydelivery": False,
        "issignaturerequired": True,
        "isresidentialdelivery": True,
    }

    print("===== GSS /rates REQUEST =====")
    print(json.dumps(payload, indent=2))

    headers = {
        "access_key": settings.GOSWEETSPOT_API_KEY,
        "site_id": settings.GOSWEETSPOT_SITE_NO,
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    r = requests.post(url, json=payload, headers=headers, timeout=30)

    print("RATES Status:", r.status_code)
    print("RATES Text:", r.text[:1000])

    try:
        return r.json()
    except Exception:
        return {"error": "invalid_json", "status_code": r.status_code, "text": r.text}


# import pycountry  # helper that converts full country name → ISO2 code

# def get_country_code(country_name):
#     try:
#         return pycountry.countries.lookup(country_name).alpha_2
#     except LookupError:
#         return "NZ"  # fallback to New Zealand if not found


def make_gss_contact_from_setting_origin():
    """Return a static Origin contact from settings (warehouse address)."""
    return {
        "Id": 0,
        "Name": getattr(settings, "WAREHOUSE_NAME", "Colan Warehouse"),
        "Address": {
            "BuildingName": "",
            "StreetAddress": getattr(settings, "WAREHOUSE_STREET", "41 Station Road"),
            "Suburb": getattr(settings, "WAREHOUSE_SUBURB", "Penrose"),
            "City": getattr(settings, "WAREHOUSE_CITY", "Auckland"),
            "PostCode": getattr(settings, "WAREHOUSE_POSTCODE", "1061"),
            "CountryCode": getattr(settings, "WAREHOUSE_COUNTRY", "NZ"),
        },
        "ContactPerson": getattr(settings, "WAREHOUSE_CONTACT", "Warehouse Manager"),
        "PhoneNumber": getattr(settings, "WAREHOUSE_PHONE", "987654321"),
        "Email": getattr(settings, "WAREHOUSE_EMAIL", "warehouse@example.com"),
    }


def make_gss_contact_from_customer(customer_data):
    """Convert your simplified customer payload to GSS Destination."""
    return {
        "Id": 0,
        "Name": customer_data.get("company_name") or customer_data.get("full_name", "Customer"),
        "Address": {
            "BuildingName": "",
            "StreetAddress": customer_data.get("street_address", ""),
            "Suburb": customer_data.get("suburb", ""),
            "City": customer_data.get("city", ""),
            "PostCode": customer_data.get("zip_code", ""),
            "CountryCode": customer_data.get("country", "NZ"),
        },
        "ContactPerson": customer_data.get("full_name", ""),
        "PhoneNumber": customer_data.get("phone", ""),
        "Email": customer_data.get("email", ""),
        "DeliveryInstructions": customer_data.get("instructions", ""),
    }


def make_gss_packages_from_items(items):
    """Convert simplified items (volume, material) into GSS packages."""
    packages = []
    for it in items:
        vol = it.get("volume_cm3", 1000)
        # crude conversion: cube root of volume → each dimension in cm
        side = round(vol ** (1/3))
        kg = max(0.5, round(vol / 5000, 2))  # rough weight estimate

        packages.append({
            "Height": side,
            "Length": side,
            "Width": side,
            "Kg": kg,
            "Type": "Box",
            "Reference": it.get("material", "Unknown"),
        })
    return packages


def make_gss_packages_from_size(size_code):
    """Map size code (S/M/L) to fixed GSS package dims and weight."""
    if not size_code:
        return []
    s = str(size_code).strip().upper()
    mapping = {
        "S": {"Height": 10, "Length": 10, "Width": 10, "Kg": 0.5, "Type": "Box", "Reference": "Size-S"},
        "M": {"Height": 20, "Length": 20, "Width": 20, "Kg": 1.5, "Type": "Box", "Reference": "Size-M"},
        "L": {"Height": 30, "Length": 30, "Width": 30, "Kg": 3.0, "Type": "Box", "Reference": "Size-L"},
    }
    pkg = mapping.get(s)
    return [pkg] if pkg else []