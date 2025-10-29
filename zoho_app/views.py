import logging
import os
import tempfile
from typing import Optional

from django.conf import settings
from django.shortcuts import redirect
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
from customer_app.models import Order
from .utils import delete_zoho_tree, get_valid_access_token

from .utils import (
    get_authorization_url,
    exchange_code_for_token,
    get_valid_access_token,
)
import requests

import uuid
import certifi
import urllib.parse


logger = logging.getLogger(__name__)

# Small, configurable defaults. Keep these minimal and override via Django settings if needed.
MAX_FILE_SIZE = getattr(settings, "ZOHO_MAX_UPLOAD_SIZE", 20 * 1024 * 1024)  # default 20MB
ALLOWED_EXT = set(getattr(settings, "ZOHO_ALLOWED_EXTENSIONS", [".stl"]))


class ZohoAuthInitView(APIView):
    """
    Redirects user to Zoho authorization URL.
    """
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        url = get_authorization_url()
        logger.info("Redirecting to Zoho OAuth URL")
        return redirect(url)


class ZohoAuthCallbackView(APIView):
    """
    Callback endpoint for OAuth. Exchanges `code` for tokens.
    NOTE: In production, persist tokens securely (DB / secrets manager).
    """
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        code = request.GET.get("code")
        if not code:
            return Response({"error": "missing code", "query": request.GET.dict()}, status=status.HTTP_400_BAD_REQUEST)

        try:
            token_data = exchange_code_for_token(code)
            # Do NOT return tokens in production responses. This is for development only.
            return Response({"token_data": token_data}, status=status.HTTP_200_OK)
        except Exception as exc:
            logger.exception("Error exchanging Zoho code")
            return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)


class ZohoAccessTokenView(APIView):
    """
    Returns a valid access token server-side. Protect this endpoint in production.
    """
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        token = get_valid_access_token()
        if token:
            return Response({"access_token": token}, status=status.HTTP_200_OK)
        return Response({"error": "no token available"}, status=status.HTTP_404_NOT_FOUND)


@csrf_exempt
def force_delete(request):
    if request.method != "POST":
        return JsonResponse({"error": "Method not allowed"}, status=405)
    try:
        payload = request.POST or request.GET
        order_id = payload.get("order_id")
        if not order_id:
            return JsonResponse({"error": "order_id required"}, status=400)
        order = Order.objects.get(id=order_id)
        folder_id = order.workdrive_folder_id
        if not folder_id:
            return JsonResponse({"error": "No workdrive_folder_id on order"}, status=404)
        token = get_valid_access_token()
        if not token:
            return JsonResponse({"error": "Zoho token missing"}, status=401)
        delete_zoho_tree(folder_id, token)
        return JsonResponse({"status": "ok", "deleted_root": folder_id})
    except Order.DoesNotExist:
        return JsonResponse({"error": "order not found"}, status=404)
    except Exception as exc:
        return JsonResponse({"error": str(exc)}, status=500)


class ZohoFileUploadView(APIView):
    """
    POST multipart/form-data with:
      - content (File)        <-- required
      - parent_id (text)      <-- optional, falls back to settings.DEFAULT_PARENT_ID
      - filename (text)       <-- optional
      - override-name-exist (text) <-- optional ('true'/'false')
    Header:
      Authorization: Zoho-oauthtoken <ACCESS_TOKEN>   <-- optional (overrides settings)
    """
    # Updated to use the correct API endpoint
    ZOHO_UPLOAD_URL = "https://www.zohoapis.in/workdrive/api/v1/upload"

    def post(self, request, *args, **kwargs):
        # 1. get file
        file_obj = request.FILES.get("content")
        if not file_obj:
            return Response({"error": "missing file field 'content' (multipart/form-data)"},
                            status=status.HTTP_400_BAD_REQUEST)

        # 2. parent_id
        parent_id = request.data.get("parent_id") or getattr(settings, "DEFAULT_PARENT_ID", None)
        if not parent_id:
            return Response({"error": "missing parent_id (form-data) and DEFAULT_PARENT_ID not configured"},
                            status=status.HTTP_400_BAD_REQUEST)

        # 3. token: prefer header if present, otherwise get valid token
        auth_header = request.headers.get("Authorization") or request.META.get("HTTP_AUTHORIZATION")
        if auth_header and auth_header.strip().lower().startswith("zoho-oauthtoken"):
            token_value = auth_header.split(None, 1)[1].strip()
            auth_value = f"Zoho-oauthtoken {token_value}"
        else:
            # Use the utility function to get a valid token
            token_value = get_valid_access_token()
            if not token_value:
                return Response({"error": "Zoho access token not available. Please authorize first."},
                                status=status.HTTP_401_UNAUTHORIZED)
            auth_value = f"Zoho-oauthtoken {token_value}"

        # 4. prepare form data to Zoho
        filename = request.data.get("filename") or getattr(file_obj, "name", "uploadfile")
        override_name_exist = request.data.get("override-name-exist", "false")
        data = {
            "parent_id": parent_id,
            "filename": filename,
            "override-name-exist": override_name_exist,
        }

        # 5. stream file to Zoho using requests (files param). Use file_obj.file which is a file-like object.
        files = {
            "content": (filename, file_obj.file, file_obj.content_type or "application/octet-stream")
        }

        headers = {
            "Authorization": auth_value,
            "Accept": "application/json",
            # requests will set Content-Type for multipart automatically
        }

        try:
            # timeout can be tuned; stream=True not required for simple multipart
            resp = requests.post(self.ZOHO_UPLOAD_URL, headers=headers, data=data, files=files, timeout=120)
        except requests.exceptions.RequestException as exc:
            logger.exception("Error calling Zoho upload API")
            return Response({"error": "failed to contact Zoho upload API", "detail": str(exc)},
                            status=status.HTTP_502_BAD_GATEWAY)

        # pass-through status and JSON (or raw text)
        content_type = resp.headers.get("Content-Type", "")
        try:
            if "application/json" in content_type:
                payload = resp.json()
            else:
                payload = {"response_text": resp.text}
        except ValueError:
            payload = {"response_text": resp.text}

        # Map Zoho's status codes to appropriate DRF responses
        if resp.status_code >= 200 and resp.status_code < 300:
            return Response(payload, status=resp.status_code)
        elif resp.status_code == 401:
            return Response(payload, status=status.HTTP_401_UNAUTHORIZED)
        elif resp.status_code == 413:
            return Response(payload, status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE)
        elif resp.status_code >= 500:
            # include zoho request-id header if available for debugging
            zoho_id = resp.headers.get("x-zoho-request-id") or resp.headers.get("x-zc-requestid")
            extra = {"zoho_request_id": zoho_id} if zoho_id else {}
            payload.update(extra)
            return Response(payload, status=status.HTTP_502_BAD_GATEWAY)
        else:
            return Response(payload, status=resp.status_code)


class ZohoStreamUploadView(APIView):
    """
    Stream upload for large files (>250MB) using Zoho's stream upload endpoint.
    
    POST form-data with:
      - x-filename (text)     <-- required, filename
      - x-parent_id (text)    <-- required, parent folder ID  
      - upload-id (text)      <-- required, unique upload ID
      - x-streammode (text)   <-- required, set to "1"
      - Content-Type (header) <-- required, application/octet-stream
      - file data (body)      <-- required, binary file data
    """
    ZOHO_STREAM_UPLOAD_URL = "https://upload.zoho.in/workdrive-api/v1/stream/upload"
    
    def post(self, request, *args, **kwargs):
        # Get required parameters
        filename = request.META.get('HTTP_X_FILENAME') or request.data.get('x-filename')
        parent_id = request.META.get('HTTP_X_PARENT_ID') or request.data.get('x-parent_id')
        upload_id = request.META.get('HTTP_UPLOAD_ID') or request.data.get('upload-id')
        stream_mode = request.META.get('HTTP_X_STREAMMODE') or request.data.get('x-streammode', '1')
        
        if not all([filename, parent_id, upload_id]):
            return Response({
                "error": "Missing required parameters: x-filename, x-parent_id, upload-id"
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Get valid access token
        token_value = get_valid_access_token()
        if not token_value:
            return Response({
                "error": "Zoho access token not available. Please authorize first."
            }, status=status.HTTP_401_UNAUTHORIZED)
        
        # Prepare headers for stream upload
        headers = {
            "Authorization": f"Zoho-oauthtoken {token_value}",
            "Accept": "application/json",
            "x-filename": filename,
            "x-parent_id": parent_id,
            "upload-id": upload_id,
            "x-streammode": stream_mode,
            "Content-Type": "application/octet-stream"
        }
        
        # Get file data - handle both form-data and binary uploads
        if 'content' in request.FILES:
            # Form-data with file field named 'content'
            file_obj = request.FILES['content']
            file_data = file_obj.read()
            if not filename:
                filename = getattr(file_obj, 'name', 'uploaded_file')
        elif hasattr(request, 'body') and request.body:
            # Raw binary data
            file_data = request.body
        else:
            return Response({
                "error": "No file data provided. Use 'content' field in form-data or raw binary data."
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            # Make stream upload request
            resp = requests.post(
                self.ZOHO_STREAM_UPLOAD_URL, 
                headers=headers, 
                data=file_data,
                timeout=300  # 5 minutes timeout for large files
            )
            
            # Parse response
            content_type = resp.headers.get("Content-Type", "")
            try:
                if "application/json" in content_type:
                    payload = resp.json()
                else:
                    payload = {"response_text": resp.text}
            except ValueError:
                payload = {"response_text": resp.text}
            
            # Return appropriate response
            if resp.status_code >= 200 and resp.status_code < 300:
                return Response(payload, status=resp.status_code)
            elif resp.status_code == 401:
                return Response({
                    "error": "Unauthorized - check your scopes",
                    "detail": payload
                }, status=status.HTTP_401_UNAUTHORIZED)
            else:
                return Response(payload, status=resp.status_code)
                
        except requests.exceptions.RequestException as exc:
            logger.exception("Error calling Zoho stream upload API")
            return Response({
                "error": "Failed to contact Zoho stream upload API", 
                "detail": str(exc)
            }, status=status.HTTP_502_BAD_GATEWAY)


# krish trying multiple file upload 
# # requirements: httpx
# import httpx
# import asyncio
# import uuid
# from django.http import JsonResponse
# from django.views.decorators.csrf import csrf_exempt
# from asgiref.sync import sync_to_async

# ZOHO_STREAM_UPLOAD_URL = "https://upload.zoho.in/workdrive-api/v1/stream/upload"

# @csrf_exempt
# async def zoho_stream_upload_async(request):
#     if request.method != "POST":
#         return JsonResponse({"error": "Method not allowed"}, status=405)

#     # Prefer header metadata, fallback to form-data
#     filename_header = request.META.get('HTTP_X_FILENAME')
#     parent_id = request.META.get('HTTP_X_PARENT_ID') or request.POST.get('x-parent_id')
#     upload_id_base = request.META.get('HTTP_UPLOAD_ID') or request.POST.get('upload-id')
#     stream_mode = request.META.get('HTTP_X_STREAMMODE') or request.POST.get('x-streammode', '1')

#     if not parent_id or not upload_id_base:
#         return JsonResponse({"error": "Missing required params: x-parent_id or upload-id"}, status=400)

#     # get token (wrap sync function)
#     token_value = await sync_to_async(get_valid_access_token)()
#     if not token_value:
#         return JsonResponse({"error": "Zoho token missing"}, status=401)

#     # get uploaded files list (wrapped sync access)
#     uploaded_files = await sync_to_async(lambda: request.FILES.getlist('content'))()
#     if not uploaded_files:
#         return JsonResponse({"error": "No files in 'content' field"}, status=400)

#     # concurrency control
#     max_concurrency = 3
#     semaphore = asyncio.Semaphore(max_concurrency)

#     async def upload_one(fobj, idx):
#         # read bytes in thread to avoid blocking event loop
#         file_bytes = await sync_to_async(fobj.read)()
#         # per-file filename (header can be used as default)
#         fname = filename_header or getattr(fobj, 'name', f'uploaded_file_{idx}')
#         # create unique upload id per file to avoid Zoho treating them as same session
#         per_file_upload_id = f"{upload_id_base}_{idx}_{uuid.uuid4().hex[:8]}"

#         headers = {
#             "Authorization": f"Zoho-oauthtoken {token_value}",
#             "Accept": "application/json",
#             "x-filename": fname,
#             "x-parent_id": parent_id,
#             "upload-id": per_file_upload_id,
#             "x-streammode": stream_mode,
#             "Content-Type": "application/octet-stream",
#         }

#         # small retry logic (1 retry)
#         attempt = 0
#         max_attempts = 2
#         last_exc = None
#         while attempt < max_attempts:
#             attempt += 1
#             async with semaphore:
#                 try:
#                     # reuse client for efficiency (created outside)
#                     resp = await client.post(
#                         ZOHO_STREAM_UPLOAD_URL,
#                         headers=headers,
#                         content=file_bytes,
#                         timeout=600,
#                     )
#                     # parse response
#                     try:
#                         payload = resp.json()
#                     except Exception:
#                         payload = {"response_text": resp.text}
#                     return {
#                         "filename": fname,
#                         "upload_id_used": per_file_upload_id,
#                         "status": resp.status_code,
#                         "payload": payload
#                     }
#                 except httpx.RequestError as exc:
#                     last_exc = exc
#                     # if retry left, continue loop
#         # if reached here, all attempts failed
#         return {"filename": fname, "error": str(last_exc)}

#     # create single AsyncClient for all requests
#     results = []
#     async with httpx.AsyncClient() as client:
#         # build tasks (capture idx)
#         tasks = [asyncio.create_task(upload_one(f, i)) for i, f in enumerate(uploaded_files, start=1)]
#         results = await asyncio.gather(*tasks)

#     return JsonResponse({"results": results}, status=207)


# Enhanced zoho_stream_upload_async with auto folder creation
import httpx
import asyncio
import uuid
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from asgiref.sync import sync_to_async
from .utils import get_valid_access_token, create_folder_zoho

ZOHO_STREAM_UPLOAD_URL = "https://upload.zoho.in/workdrive-api/v1/stream/upload"

@csrf_exempt
async def zoho_stream_upload_async(request):
    if request.method != "POST":
        return JsonResponse({"error": "Method not allowed"}, status=405)

    # Get parameters from headers or form-data
    filename_header = request.META.get('HTTP_X_FILENAME')
    parent_id = request.META.get('HTTP_X_PARENT_ID') or request.POST.get('x-parent_id')
    upload_id_base = request.META.get('HTTP_UPLOAD_ID') or request.POST.get('upload-id')
    stream_mode = request.META.get('HTTP_X_STREAMMODE') or request.POST.get('x-streammode', '1')

    # NEW: Auto folder creation parameters
    auto_create_folder = request.META.get('HTTP_X_AUTO_CREATE_FOLDER') or request.POST.get('x-auto_create_folder', 'false')
    folder_name = request.META.get('HTTP_X_FOLDER_NAME') or request.POST.get('x-folder_name')

    if not parent_id or not upload_id_base:
        return JsonResponse({"error": "Missing required params: x-parent_id or upload-id"}, status=400)

    # Get token
    token_value = await sync_to_async(get_valid_access_token)()
    if not token_value:
        return JsonResponse({"error": "Zoho token missing"}, status=401)

    # NEW: Auto create folder if requested
    actual_parent_id = parent_id
    folder_info = None
    
    if auto_create_folder.lower() == 'true':
        if not folder_name:
            return JsonResponse({"error": "x-folder_name required when x-auto_create_folder is true"}, status=400)
        
        try:
            # Create folder synchronously (wrapped)
            folder_result = await sync_to_async(create_folder_zoho)(parent_id, token_value, folder_name)
            actual_parent_id, created_folder_name, folder_link = folder_result
            folder_info = {
                "folder_id": actual_parent_id,
                "folder_name": created_folder_name,
                "folder_link": folder_link
            }
            print(f"✅ Folder created: {created_folder_name} (ID: {actual_parent_id})")
        except Exception as e:
            return JsonResponse({"error": f"Failed to create folder: {str(e)}"}, status=500)

    # Get uploaded files
    uploaded_files = await sync_to_async(lambda: request.FILES.getlist('content'))()
    if not uploaded_files:
        return JsonResponse({"error": "No files in 'content' field"}, status=400)

    # Concurrency control
    max_concurrency = 3
    semaphore = asyncio.Semaphore(max_concurrency)

    async def upload_one(fobj, idx):
        # Read file bytes
        file_bytes = await sync_to_async(fobj.read)()
        fname = filename_header or getattr(fobj, 'name', f'uploaded_file_{idx}')
        per_file_upload_id = f"{upload_id_base}_{idx}_{uuid.uuid4().hex[:8]}"

        headers = {
            "Authorization": f"Zoho-oauthtoken {token_value}",
            "Accept": "application/json",
            "x-filename": fname,
            "x-parent_id": actual_parent_id,  # Use actual parent (could be new folder)
            "upload-id": per_file_upload_id,
            "x-streammode": stream_mode,
            "Content-Type": "application/octet-stream",
        }

        # Retry logic
        attempt = 0
        max_attempts = 2
        last_exc = None
        
        while attempt < max_attempts:
            attempt += 1
            async with semaphore:
                try:
                    resp = await client.post(
                        ZOHO_STREAM_UPLOAD_URL,
                        headers=headers,
                        content=file_bytes,
                        timeout=600,
                    )
                    try:
                        payload = resp.json()
                    except Exception:
                        payload = {"response_text": resp.text}
                    
                    return {
                        "filename": fname,
                        "upload_id_used": per_file_upload_id,
                        "status": resp.status_code,
                        "payload": payload,
                        "uploaded_to_folder": actual_parent_id
                    }
                except httpx.RequestError as exc:
                    last_exc = exc
                    
        return {"filename": fname, "error": str(last_exc)}

    # Upload all files
    results = []
    async with httpx.AsyncClient() as client:
        tasks = [asyncio.create_task(upload_one(f, i)) for i, f in enumerate(uploaded_files, start=1)]
        results = await asyncio.gather(*tasks)

    # Build response
    response_data = {
        "results": results,
        "total_files": len(uploaded_files)
    }
    
    # Add folder info if created
    if folder_info:
        response_data["folder_created"] = folder_info
        
    return JsonResponse(response_data, status=207)


