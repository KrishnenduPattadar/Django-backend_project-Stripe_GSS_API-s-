# zoho_app/urls.py

from django.urls import path
from .views import (
    ZohoAuthInitView,
    ZohoAuthCallbackView,
    ZohoAccessTokenView,
    ZohoFileUploadView,
    ZohoStreamUploadView,
    zoho_stream_upload_async,
    force_delete,
)

urlpatterns = [
    path("authorize/", ZohoAuthInitView.as_view(), name="zoho_authorize"),
    path("callback/", ZohoAuthCallbackView.as_view(), name="zoho_callback"),
    path("token/", ZohoAccessTokenView.as_view(), name="zoho_access_token"),
    path("upload/", ZohoFileUploadView.as_view(), name="zoho-file-upload"),
    path("stream-upload/", ZohoStreamUploadView.as_view(), name="zoho-stream-upload"),
    path("stream-upload-async/", zoho_stream_upload_async, name="zoho-stream-upload-async"),
    path("force-delete/", force_delete, name="zoho-force-delete"),

]
