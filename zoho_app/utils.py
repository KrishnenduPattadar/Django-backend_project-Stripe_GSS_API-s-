# zoho_app/utils.py  -- Updated with correct scopes for stream upload
import os
import logging
import json
import time
from typing import Optional
from urllib.parse import urlencode
from pathlib import Path
import requests
from rest_framework import status

BASE = Path(os.getenv("BASE_DIR", "."))
TOKEN_STORE = Path(os.getenv("ZOHO_TOKEN_STORE", str(BASE / "zoho_tokens.json")))

ZOHO_CLIENT_ID = os.getenv("ZOHO_CLIENT_ID")
ZOHO_CLIENT_SECRET = os.getenv("ZOHO_CLIENT_SECRET")
ZOHO_REDIRECT_URI = os.getenv("ZOHO_REDIRECT_URI")
ZOHO_ACCOUNTS_BASE = os.getenv("ZOHO_ACCOUNTS_BASE", "https://accounts.zoho.in")
ZOHO_API_BASE = os.getenv("ZOHO_API_BASE", "https://www.zohoapis.in")
ZOHO_UPLOAD_BASE = os.getenv("ZOHO_UPLOAD_BASE", "https://upload.zoho.in")
ZOHO_DEFAULT_PARENT_FOLDER_ID = os.getenv("ZOHO_DEFAULT_PARENT_FOLDER_ID")

# Updated scopes specifically for stream upload API
DEFAULT_SCOPES = os.getenv(
    "ZOHO_OAUTH_SCOPES",
    "WorkDrive.files.ALL,ZohoFiles.files.ALL"  # This gives you full access
)
def _save(token: dict) -> None:
    token = dict(token)
    token.setdefault("refresh_token", os.getenv("ZOHO_REFRESH_TOKEN"))
    # compute expires_at with small margin
    expires_in = int(token.get("expires_in", 3600))
    token["expires_at"] = int(time.time()) + max(expires_in - 60, 30)
    TOKEN_STORE.parent.mkdir(parents=True, exist_ok=True)
    TOKEN_STORE.write_text(json.dumps(token, indent=2))

def _load() -> Optional[dict]:
    if not TOKEN_STORE.exists():
        return None
    try:
        return json.loads(TOKEN_STORE.read_text())
    except Exception:
        return None

def get_authorization_url(state: str | None = None, scopes: str | None = None) -> str:
    scopes = scopes or DEFAULT_SCOPES
    params = {
        "scope": scopes,
        "client_id": ZOHO_CLIENT_ID,
        "response_type": "code",
        "access_type": "offline",
        "redirect_uri": ZOHO_REDIRECT_URI,
        "prompt": "consent",
    }
    if state:
        params["state"] = state
    return f"{ZOHO_ACCOUNTS_BASE}/oauth/v2/auth?{urlencode(params)}"

def exchange_code_for_token(code: str) -> dict:
    url = f"{ZOHO_ACCOUNTS_BASE}/oauth/v2/token"
    payload = {
        "grant_type": "authorization_code",
        "client_id": ZOHO_CLIENT_ID,
        "client_secret": ZOHO_CLIENT_SECRET,
        "redirect_uri": ZOHO_REDIRECT_URI,
        "code": code,
    }
    r = requests.post(url, data=payload, timeout=15)
    r.raise_for_status()
    data = r.json()
    _save(data)
    return data

def refresh_access_token(refresh_token: str) -> dict:
    url = f"{ZOHO_ACCOUNTS_BASE}/oauth/v2/token"
    payload = {
        "grant_type": "refresh_token",
        "client_id": ZOHO_CLIENT_ID,
        "client_secret": ZOHO_CLIENT_SECRET,
        "refresh_token": refresh_token,
    }
    r = requests.post(url, data=payload, timeout=15)
    r.raise_for_status()
    data = r.json()
    # Keep refresh token if Zoho does not return one
    data["refresh_token"] = data.get("refresh_token") or refresh_token
    _save(data)
    return data

def get_valid_access_token() -> Optional[str]:
    token = _load()
    if not token:
        env_rt = os.getenv("ZOHO_REFRESH_TOKEN")
        if not env_rt:
            return None
        try:
            token = refresh_access_token(env_rt)
            return token.get("access_token")
        except Exception:
            return None

    expires_at = int(token.get("expires_at", 0))
    if time.time() >= expires_at:
        rt = token.get("refresh_token") or os.getenv("ZOHO_REFRESH_TOKEN")
        if not rt:
            return None
        try:
            token = refresh_access_token(rt)
            return token.get("access_token")
        except Exception:
            return None

    return token.get("access_token")

def load_token():
    """Load Zoho token JSON from file."""
    if not TOKEN_STORE.exists():
        return None
    try:
        with TOKEN_STORE.open("r") as f:
            data = json.load(f)
        if isinstance(data, dict) and "token_data" in data:
            return data["token_data"]
        return data
    except Exception:
        return None



# zoho_app/utils.py  -- Updated with correct scopes for stream upload
import os
import json
import time
from typing import Optional
from urllib.parse import urlencode
from pathlib import Path
import requests

BASE = Path(os.getenv("BASE_DIR", "."))
TOKEN_STORE = Path(os.getenv("ZOHO_TOKEN_STORE", str(BASE / "zoho_tokens.json")))

ZOHO_CLIENT_ID = os.getenv("ZOHO_CLIENT_ID")
ZOHO_CLIENT_SECRET = os.getenv("ZOHO_CLIENT_SECRET")
ZOHO_REDIRECT_URI = os.getenv("ZOHO_REDIRECT_URI")
ZOHO_ACCOUNTS_BASE = os.getenv("ZOHO_ACCOUNTS_BASE", "https://accounts.zoho.in")

# Updated scopes specifically for stream upload API
DEFAULT_SCOPES = os.getenv(
    "ZOHO_OAUTH_SCOPES",
    "WorkDrive.files.ALL"  # This gives you full access
)
def _save(token: dict) -> None:
    token = dict(token)
    token.setdefault("refresh_token", os.getenv("ZOHO_REFRESH_TOKEN"))
    # compute expires_at with small margin
    expires_in = int(token.get("expires_in", 3600))
    token["expires_at"] = int(time.time()) + max(expires_in - 60, 30)
    TOKEN_STORE.parent.mkdir(parents=True, exist_ok=True)
    TOKEN_STORE.write_text(json.dumps(token, indent=2))

def _load() -> Optional[dict]:
    if not TOKEN_STORE.exists():
        return None
    try:
        return json.loads(TOKEN_STORE.read_text())
    except Exception:
        return None

def get_authorization_url(state: str | None = None, scopes: str | None = None) -> str:
    scopes = scopes or DEFAULT_SCOPES
    params = {
        "scope": scopes,
        "client_id": ZOHO_CLIENT_ID,
        "response_type": "code",
        "access_type": "offline",
        "redirect_uri": ZOHO_REDIRECT_URI,
        "prompt": "consent",
    }
    if state:
        params["state"] = state
    return f"{ZOHO_ACCOUNTS_BASE}/oauth/v2/auth?{urlencode(params)}"

def exchange_code_for_token(code: str) -> dict:
    url = f"{ZOHO_ACCOUNTS_BASE}/oauth/v2/token"
    payload = {
        "grant_type": "authorization_code",
        "client_id": ZOHO_CLIENT_ID,
        "client_secret": ZOHO_CLIENT_SECRET,
        "redirect_uri": ZOHO_REDIRECT_URI,
        "code": code,
    }
    r = requests.post(url, data=payload, timeout=15)
    r.raise_for_status()
    data = r.json()
    _save(data)
    return data

def refresh_access_token(refresh_token: str) -> dict:
    url = f"{ZOHO_ACCOUNTS_BASE}/oauth/v2/token"
    payload = {
        "grant_type": "refresh_token",
        "client_id": ZOHO_CLIENT_ID,
        "client_secret": ZOHO_CLIENT_SECRET,
        "refresh_token": refresh_token,
    }
    r = requests.post(url, data=payload, timeout=15)
    r.raise_for_status()
    data = r.json()
    # Keep refresh token if Zoho does not return one
    data["refresh_token"] = data.get("refresh_token") or refresh_token
    _save(data)
    return data

def get_valid_access_token() -> Optional[str]:
    token = _load()
    if not token:
        env_rt = os.getenv("ZOHO_REFRESH_TOKEN")
        if not env_rt:
            return None
        try:
            token = refresh_access_token(env_rt)
            return token.get("access_token")
        except Exception:
            return None

    expires_at = int(token.get("expires_at", 0))
    if time.time() >= expires_at:
        rt = token.get("refresh_token") or os.getenv("ZOHO_REFRESH_TOKEN")
        if not rt:
            return None
        try:
            token = refresh_access_token(rt)
            return token.get("access_token")
        except Exception:
            return None

    return token.get("access_token")

def load_token():
    """Load Zoho token JSON from file."""
    if not TOKEN_STORE.exists():
        return None
    try:
        with TOKEN_STORE.open("r") as f:
            data = json.load(f)
        if isinstance(data, dict) and "token_data" in data:
            return data["token_data"]
        return data
    except Exception:
        return None

# krish for create folder in zoho workdrive
def create_folder_zoho(folder_id, access_token, folder_name):
    url = "https://www.zohoapis.in/workdrive/api/v1/files"
 
    headers = {
        "Authorization": f"Zoho-oauthtoken {access_token}",
        "Content-Type": "application/json"
    }
 
    payload = {
        "data": {
            "attributes": {
                "name": folder_name,
                "parent_id": folder_id
            },
            "type": "files"
        }
    }
 
    try:
        result = requests.post(url, headers=headers, json=payload)
        result.raise_for_status()
        print(f"✅ Folder created successfully, status: {result.status_code}")
 
        response_json = result.json()
        folder_id = response_json["data"]["id"]
        folder_name = response_json["data"]["attributes"]["name"]
        folder_link = response_json["data"]["attributes"]["permalink"]
 
        return folder_id,folder_name,folder_link
   
    except requests.HTTPError as httperr:
        raise Exception(f"❌ HTTP error occurred: {str(httperr)}")
    except Exception as e:
        raise Exception(f"❌ Other error occurred: {str(e)}")
 

 
# def standard_response(message, data=None, error=None, status_code=status.HTTP_200_OK):
#     response = {
#         "status": status_code,
#         "message": message,
#     }
 
#     if data is not None:
#         response["data"] = data
#     if error is not None:
#         response["error"] = error
 
#     return Response(response, status=status_code)

# --------- Additional helpers for order folder management and conditional deletion ---------
# krish flow is that --⬇️
# Order placed → Folder created in Zoho (order-<id>).

# STL files uploaded → Files linked to order go inside that folder.

# If unpaid → After delay (e.g., 5 min), folder auto-deletes.

# Supports large files → Stream upload with Zoho’s special API.

#££££££££ Normal files → upload_file_to_zoho
#££££££££ Big files → stream_upload_file
import threading
from django.utils import timezone
from customer_app.models import Order
import httpx
import uuid
import os
from django.core.mail import EmailMultiAlternatives
from django.conf import settings

logger = logging.getLogger(__name__)

# Upload local file to Zoho WorkDrive
def upload_file_to_zoho(parent_id: str, access_token: str, file_path: str, filename: str) -> dict:
    """Upload a single local file to Zoho WorkDrive under parent_id."""
    url = f"{ZOHO_API_BASE}/workdrive/api/v1/upload"
    headers = {"Authorization": f"Zoho-oauthtoken {access_token}"}
    data = {"parent_id": parent_id, "filename": filename, "override-name-exist": "true"}
    with open(file_path, "rb") as f:
        files = {"content": (filename, f, "application/octet-stream")}
        resp = requests.post(url, headers=headers, data=data, files=files, timeout=300)
    try:
        return resp.json()
    except ValueError:
        return {"status_code": resp.status_code, "text": resp.text}

# Delete a file/folder in Zoho WorkDrive
# def delete_zoho_item(item_id: str, access_token: str) -> dict:
#     """Delete a file/folder by id in Zoho WorkDrive."""
#     headers = {"Authorization": f"Zoho-oauthtoken {access_token}", "Accept": "application/json"}
#     if ZOHO_DEFAULT_PARENT_FOLDER_ID:
#         headers["X-WORKDRIVE-TEAM-ID"] = ZOHO_DEFAULT_PARENT_FOLDER_ID
#     # Attempt direct DELETE
#     url_delete = f"{ZOHO_API_BASE}/workdrive/api/v1/files/{item_id}"
#     resp = requests.delete(url_delete, headers=headers, timeout=60)
#     if 200 <= resp.status_code < 300:
#         try:
#             return resp.json()
#         except ValueError:
#             return {"status_code": resp.status_code, "text": resp.text}
#     # Fallback: move to trash endpoint
#     url_trash = f"{ZOHO_API_BASE}/workdrive/api/v1/files/{item_id}/trash"
#     try:
#         resp2 = requests.post(url_trash, headers=headers, timeout=60)
#         if 200 <= resp2.status_code < 300:
#             try:
#                 return resp2.json()
#             except ValueError:
#                 return {"status_code": resp2.status_code, "text": resp2.text}
#         logger.warning("Zoho delete failed: status=%s text=%s", resp2.status_code, resp2.text[:500])
#     except Exception as exc:
#         logger.exception("Zoho delete/trash request error for item %s: %s", item_id, exc)
#     # Return first response details for diagnostics
#     try:
#         return resp.json()
#     except ValueError:
#         return {"status_code": resp.status_code, "text": resp.text}

# def list_zoho_children(parent_id: str, access_token: str) -> list[dict]:
#     """List direct children (files/folders) under a folder id."""
#     headers = {"Authorization": f"Zoho-oauthtoken {access_token}", "Accept": "application/json"}
#     if ZOHO_DEFAULT_PARENT_FOLDER_ID:
#         headers["X-WORKDRIVE-TEAM-ID"] = ZOHO_DEFAULT_PARENT_FOLDER_ID
#     url = f"{ZOHO_API_BASE}/workdrive/api/v1/files/{parent_id}/files"
#     try:
#         resp = requests.get(url, headers=headers, timeout=60)
#         if 200 <= resp.status_code < 300:
#             data = resp.json()
#             return data.get("data", []) if isinstance(data, dict) else []
#         logger.warning("List children failed: status=%s text=%s", resp.status_code, resp.text[:500])
#     except Exception:
#         logger.exception("Error listing children for %s", parent_id)
#     return []

# def delete_zoho_tree(root_folder_id: str, access_token: str) -> None:
#     """Best-effort recursive delete: delete children first, then the folder."""
#     stack = [root_folder_id]
#     visited = set()
#     # Depth-first: collect children first
#     order: list[str] = []
#     while stack:
#         node = stack.pop()
#         if node in visited:
#             continue
#         visited.add(node)
#         order.append(node)
#         for child in list_zoho_children(node, access_token):
#             child_id = child.get("id")
#             if child_id:
#                 stack.append(child_id)
#     # delete in reverse (children → parent)
#     for item_id in reversed(order):
#         try:
#             delete_zoho_item(item_id, access_token)
#         except Exception:
#             logger.exception("Failed deleting Zoho item %s", item_id)

def delete_zoho_item(item_id: str, access_token: str) -> dict:
    """Delete a file/folder by moving it to trash in Zoho WorkDrive."""
    headers = {
        "Authorization": f"Zoho-oauthtoken {access_token}",
        "Accept": "application/json",
        "Content-Type": "application/json"
    }
    
    # Use trash endpoint (this works for both files and folders with contents)
    url_trash = f"{ZOHO_API_BASE}/workdrive/api/v1/files/{item_id}/trash"
    
    try:
        resp = requests.post(url_trash, headers=headers, timeout=60)
        
        if resp.status_code in [200, 204]:
            logger.info(f"Successfully moved item {item_id} to trash")
            return {"success": True, "status_code": resp.status_code}
        elif resp.status_code == 404:
            logger.info(f"Item {item_id} not found (might be already deleted)")
            return {"success": True, "status_code": 404, "message": "Item not found"}
        else:
            error_msg = f"Failed to trash item {item_id}: status={resp.status_code}"
            try:
                error_data = resp.json()
                error_msg += f", error={error_data}"
            except:
                error_msg += f", text={resp.text[:500]}"
            logger.error(error_msg)
            return {"success": False, "status_code": resp.status_code, "error": resp.text[:500]}
            
    except requests.exceptions.Timeout:
        logger.error(f"Timeout while deleting item {item_id}")
        return {"success": False, "error": "Request timeout"}
    except Exception as exc:
        logger.exception(f"Error deleting Zoho item {item_id}: {exc}")
        return {"success": False, "error": str(exc)}


def list_zoho_children(parent_id: str, access_token: str) -> list[dict]:
    """List direct children (files/folders) under a folder id."""
    headers = {
        "Authorization": f"Zoho-oauthtoken {access_token}",
        "Accept": "application/json"
    }
    
    # Use the correct endpoint with parent_id in the path
    url = f"{ZOHO_API_BASE}/workdrive/api/v1/files/{parent_id}/files"
    
    try:
        resp = requests.get(url, headers=headers, timeout=60)
        
        if resp.status_code == 200:
            data = resp.json()
            items = data.get("data", [])
            logger.info(f"Found {len(items)} items in folder {parent_id}")
            return items
        elif resp.status_code == 404:
            logger.info(f"Folder {parent_id} not found")
            return []
        else:
            logger.warning(f"List children failed for {parent_id}: status={resp.status_code}")
            try:
                error_data = resp.json()
                logger.warning(f"Error details: {error_data}")
            except:
                logger.warning(f"Response text: {resp.text[:500]}")
            return []
            
    except Exception as exc:
        logger.exception(f"Error listing children for {parent_id}: {exc}")
        return []


def delete_zoho_tree(root_folder_id: str, access_token: str) -> bool:
    """
    Delete a folder and all its contents.
    For Zoho WorkDrive, deleting a folder automatically deletes its contents.
    """
    try:
        # First, try to delete the folder directly
        # Zoho handles recursive deletion automatically for folders
        result = delete_zoho_item(root_folder_id, access_token)
        
        if result.get("success"):
            logger.info(f"Successfully deleted folder tree with root {root_folder_id}")
            return True
        else:
            logger.error(f"Failed to delete folder tree {root_folder_id}: {result}")
            
            # If the folder has contents and Zoho doesn't auto-delete, try manual approach
            if "has contents" in str(result.get("error", "")).lower():
                logger.info("Attempting to delete folder contents first...")
                
                # List and delete children
                children = list_zoho_children(root_folder_id, access_token)
                for child in children:
                    child_id = child.get("id")
                    if child_id:
                        child_type = child.get("type", "unknown")
                        logger.info(f"Deleting child {child_type}: {child_id}")
                        
                        # If child is a folder, recursively delete it
                        if child_type == "folder":
                            delete_zoho_tree(child_id, access_token)
                        else:
                            delete_zoho_item(child_id, access_token)
                
                # Try deleting the parent folder again
                final_result = delete_zoho_item(root_folder_id, access_token)
                return final_result.get("success", False)
            
            return False
            
    except Exception as exc:
        logger.exception(f"Failed to delete folder tree {root_folder_id}: {exc}")
        return False


# Simplified version if the above doesn't work
def force_delete_folder(folder_id: str, access_token: str) -> dict:
    """
    Force delete a folder using the trash endpoint.
    This should work even if the folder has contents.
    """
    headers = {
        "Authorization": f"Zoho-oauthtoken {access_token}",
        "Accept": "application/json"
    }
    
    url = f"{ZOHO_API_BASE}/workdrive/api/v1/files/{folder_id}/trash"
    
    try:
        # Move to trash (this should handle folders with contents)
        resp = requests.post(url, headers=headers, timeout=60)
        
        if resp.status_code in [200, 204]:
            logger.info(f"Folder {folder_id} moved to trash successfully")
            return {"success": True, "message": "Folder deleted"}
        elif resp.status_code == 404:
            logger.info(f"Folder {folder_id} not found (may be already deleted)")
            return {"success": True, "message": "Folder not found"}
        else:
            error_msg = f"Failed to delete folder: {resp.status_code}"
            try:
                error_data = resp.json()
                error_msg += f" - {error_data}"
            except:
                error_msg += f" - {resp.text[:200]}"
            logger.error(error_msg)
            return {"success": False, "error": error_msg}
            
    except Exception as e:
        logger.exception(f"Exception during folder deletion: {e}")
        return {"success": False, "error": str(e)}



# Make folder "order-<id>", upload all STL files inside
def create_folder_and_upload_order_files(order, parent_id: str) -> tuple[str | None, list[dict]]:
    """Create folder 'order-<id>' and upload all STL files for the order.
    Returns (folder_id, upload_results).
    """
    access_token = get_valid_access_token()
    if not access_token:
        return None, [{"error": "Zoho access token not available"}]

    folder_name = f"order-{order.id}"
    folder_id, _, _ = create_folder_zoho(parent_id, access_token, folder_name)

    upload_results: list[dict] = []
    # Upload each STL file linked to the order items
    for item in order.items.select_related("stl_file").all():
        stl = item.stl_file
        try:
            file_path = getattr(stl.file, "path", None)
        except Exception:
            file_path = None
        if not file_path:
            upload_results.append({"file": stl.file_name, "error": "local file path missing"})
            continue
        result = upload_file_to_zoho(folder_id, access_token, file_path, stl.file_name)
        upload_results.append(result)

    return folder_id, upload_results

# Runs a background timer, deletes folder if not paid
# def schedule_delete_folder_if_unpaid(order_id, folder_id: str, delay_seconds: int = 300) -> None:
#     """Schedule deletion of the Zoho folder if order is not paid within delay."""
#     def _task():
#         try:
#             order = Order.objects.get(id=order_id)
#             if order.payment_status != "done":
#                 # 1) Delete folder from Zoho (best-effort)
#                 token = get_valid_access_token()
#                 if token:
#                     try:
#                         # Try recursive delete tree to ensure non-empty folders are removed
#                         delete_zoho_tree(folder_id, token)
#                         logger.info("Zoho folder tree deleted for order %s (root=%s)", order_id, folder_id)
#                     except Exception:
#                         logger.exception("Zoho delete raised for order %s", order_id)
#                 else:
#                     logger.warning("Zoho token unavailable at deletion time for order %s", order_id)

#                 # 2) Delete local STL files associated with this order (best-effort)
#                 try:
#                     for item in list(order.items.select_related("stl_file").all()):
#                         stl = item.stl_file
#                         # delete actual file from storage
#                         try:
#                             if stl and stl.file:
#                                 path = getattr(stl.file, "path", None)
#                                 stl.file.delete(save=False)
#                                 logger.info("Deleted local file: %s", path)
#                         except Exception:
#                             logger.exception("Failed deleting local file for STL %s", getattr(stl, "id", None))
#                         # delete STLFile row
#                         try:
#                             if stl:
#                                 stl_id = str(stl.id)
#                                 stl.delete()
#                                 logger.info("Deleted STL DB row: %s", stl_id)
#                         except Exception:
#                             logger.exception("Failed deleting STL DB row")
#                 except Exception:
#                     logger.exception("Error iterating order items for local deletion (order %s)", order_id)

#                 # 3) Notify customer via email
#                 try:
#                     _send_payment_due_deletion_email(order)
#                 except Exception:
#                     logger.exception("Failed to send deletion email for order %s", order_id)
#         except Order.DoesNotExist:
#             # If order vanished, best-effort delete
#             token = get_valid_access_token()
#             if token:
#                 try:
#                     delete_zoho_item(folder_id, token)
#                 except Exception:
#                     logger.exception("Zoho delete raised for missing order %s", order_id)
#         except Exception:
#             # swallow to avoid crashing thread
#             logger.exception("Unhandled exception in delete scheduler for order %s", order_id)
#     timer = threading.Timer(delay_seconds, _task)
#     timer.daemon = True
#     timer.start()

def schedule_delete_folder_if_unpaid(order_id, folder_id: str, delay_seconds: int = 300) -> None:
    """Schedule deletion of the Zoho folder if order is not paid within delay."""
    def _task():
        try:
            order = Order.objects.get(id=order_id)
            if order.payment_status != "done":
                token = get_valid_access_token()
                if token:
                    # Use the force delete function for folders
                    result = force_delete_folder(folder_id, token)
                    if result.get("success"):
                        logger.info(f"Zoho folder deleted for order {order_id} (folder_id={folder_id})")
                    else:
                        logger.error(f"Failed to delete Zoho folder for order {order_id}: {result.get('error')}")
                else:
                    logger.warning(f"No valid Zoho token available for deleting order {order_id} folder")
                
                # Continue with local file deletion and email notification
                # ... rest of your existing code ...
                
        except Order.DoesNotExist:
            logger.warning(f"Order {order_id} not found, attempting folder cleanup anyway")
            token = get_valid_access_token()
            if token:
                force_delete_folder(folder_id, token)
        except Exception as exc:
            logger.exception(f"Unexpected error in delete scheduler for order {order_id}: {exc}")
    
    timer = threading.Timer(delay_seconds, _task)
    timer.daemon = True
    timer.start()


# For large file uploads using streaming API
def stream_upload_file(parent_id: str, access_token: str, filename: str, file_bytes: bytes, upload_id: str | None = None) -> dict:
    """Use Zoho WorkDrive stream upload endpoint to upload large files."""
    url = f"{ZOHO_UPLOAD_BASE}/workdrive-api/v1/stream/upload"
    headers = {
        "Authorization": f"Zoho-oauthtoken {access_token}",
        "Accept": "application/json",
        "x-filename": filename,
        "x-parent_id": parent_id,
        "upload-id": upload_id or str(uuid.uuid4()),
        "x-streammode": "1",
        "Content-Type": "application/octet-stream",
    }
    try:
        with httpx.Client(timeout=600) as client:
            resp = client.post(url, headers=headers, content=file_bytes)
            try:
                return resp.json()
            except ValueError:
                return {"status_code": resp.status_code, "text": resp.text}
    except Exception as exc:
        return {"error": str(exc)}


def _send_payment_due_deletion_email(order: Order) -> None:
    """Send a notification email to customer that their data was deleted due to unpaid order."""
    subject = "Your uploaded 3D files were deleted due to unpaid order"
    from_email = getattr(settings, "DEFAULT_FROM_EMAIL", None)
    if not from_email:
        return
    customer = order.customer
    to = [customer.email] if customer and customer.email else []
    if not to:
        return
    body_html = (
        f"<p>Hello {customer.name or customer.email},</p>"
        f"<p>Your order <strong>{order.id}</strong> remained unpaid for 5 minutes, so the uploaded STL files were deleted from our system and Zoho WorkDrive.</p>"
        f"<p>If this was a mistake, please re-upload your files and complete payment.</p>"
        f"<p>Thank you,<br/>3D Hub</p>"
    )
    msg = EmailMultiAlternatives(subject, "", from_email, to)
    msg.attach_alternative(body_html, "text/html")
    msg.send()
 