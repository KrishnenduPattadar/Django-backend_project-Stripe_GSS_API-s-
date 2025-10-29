# # customer_app/services.py
# import logging
# import os
# from django.conf import settings
# from django.db.models import Prefetch
# from .models import Order, STLFile


# logger = logging.getLogger(__name__)

# def _extract_id_from_response(resp):
#     """Defensive extraction of id from Zoho response shapes."""
#     if not isinstance(resp, dict):
#         return None
#     # common patterns: {"data":[{"id":"..."}]} or {"data":{"id":"..."}} or {"id":"..."}
#     data = resp.get("data")
#     if isinstance(data, list) and data:
#         return data[0].get("id")
#     if isinstance(data, dict):
#         return data.get("id")
#     return resp.get("id")


# def handle_payment_success(order_or_id) -> bool:
#     """
#     Idempotent uploader:
#      - accepts Order instance or order_id (UUID/string)
#      - attempts to create an order subfolder (best-effort)
#      - uploads each STLFile for the order items (skips if already uploaded)
#      - writes workdrive_file_id back to STLFile
#      - never raises; returns True if at least one file was uploaded
#     """
#     # fetch order instance
#     try:
#         if hasattr(order_or_id, "id"):
#             order = order_or_id
#         else:
#             order = (
#                 Order.objects
#                 .select_related("customer")
#                 .prefetch_related(Prefetch("items__stl_file", queryset=STLFile.objects.all()))
#                 .get(id=order_or_id)
#             )
#     except Order.DoesNotExist:
#         logger.error("Order not found in handle_payment_success: %s", order_or_id)
#         return False
#     except Exception:
#         logger.exception("Unexpected error fetching order %s", order_or_id)
#         return False

#     parent_id = getattr(settings, "ZOHO_DEFAULT_PARENT_FOLDER_ID", None)
#     if not parent_id:
#         logger.error("ZOHO_DEFAULT_PARENT_FOLDER_ID not set — cannot upload to WorkDrive.")
#         return False

#     # Create a subfolder for the order (best-effort)
#     folder_name = f"order-{order.id}"
#     folder_id = None
#     try:
#         resp = WorkDriveService.create_folder(parent_id=parent_id, name=folder_name)
#         logger.debug("WorkDrive.create_folder response: %s", resp)
#         folder_id = _extract_id_from_response(resp)
#     except Exception:
#         logger.exception("create_folder failed; will fallback to parent folder for uploads.")

#     upload_parent = folder_id or parent_id
#     logger.info("Uploading to WorkDrive parent id=%s (order=%s)", upload_parent, order.id)

#     any_uploaded = False

#     for item in order.items.all():
#         stl = getattr(item, "stl_file", None)
#         if not stl:
#             logger.warning("OrderItem %s has no stl_file relation; skipping", getattr(item, "id", "unknown"))
#             continue

#         # Idempotency: skip if already uploaded
#         if stl.workdrive_file_id:
#             logger.info("Skipping STLFile %s — already uploaded (workdrive_file_id=%s)", stl.id, stl.workdrive_file_id)
#             continue

#         # Get local path
#         try:
#             local_path = getattr(stl.file, "path", None)
#         except Exception:
#             local_path = None
#         if not local_path or not os.path.exists(local_path):
#             logger.error("Local file missing for STLFile %s: %s", stl.id, local_path)
#             continue

#         # Attempt upload
#         try:
#             upload_resp = WorkDriveService.upload_file(local_path, parent_id=upload_parent)
#             logger.debug("WorkDrive.upload_file response: %s", upload_resp)
#             uploaded_id = _extract_id_from_response(upload_resp)
#             if uploaded_id:
#                 stl.workdrive_file_id = uploaded_id
#                 stl.save(update_fields=["workdrive_file_id"])
#                 logger.info("Saved workdrive_file_id=%s for STLFile %s", uploaded_id, stl.id)
#                 any_uploaded = True
#             else:
#                 logger.warning("upload_file returned no id for STLFile %s. resp=%s", stl.id, upload_resp)
#         except Exception:
#             logger.exception("Failed to upload STL file %s for order %s", stl.id, order.id)
#             # continue with next file

#     if any_uploaded:
#         logger.info("WorkDrive upload completed for order %s", order.id)
#     else:
#         logger.warning("No files uploaded for order %s", order.id)

#     return any_uploaded
