from rest_framework.permissions import BasePermission

from customer_app.models import Customer


class HasDynamicPermission(BasePermission):
    """
    Custom permission system based on user's permissions dict (from JWT/session).
    """

    method_permission_map = {
        "GET": "can_read",
        "POST": "can_create",
        "PUT": "can_update",
        "PATCH": "can_update",
        "DELETE": "can_delete",
    }

    def has_permission(self, request, view):
        # Superuser always allowed
        if request.user and getattr(request.user, "is_superuser", False):
            return True

        # Get model name dynamically from view if possible
        model_name = None
        if hasattr(view, "queryset") and view.queryset is not None:
            model_name = view.queryset.model.__name__
        elif hasattr(view, "serializer_class"):
            model_name = view.serializer_class.Meta.model.__name__

        if not model_name:
            return False  # no model found, deny

        # Map HTTP method to required action
        action = self.method_permission_map.get(request.method)
        if not action:
            return False

        # Get permissions from user object (assuming set at login)
        user_permissions = getattr(request.user, "permissions", [])
        # user_permissions should be list of dicts (like in your JWT)

        # Find permissions for this model
        for perm in user_permissions:
            if perm.get("model_name") == model_name:
                return perm.get(action, False)

        return False  # no explicit permission → deny


class IsCustomerAuthenticated(BasePermission):
    """
    Allows access only to authenticated Customers.
    """

    def has_permission(self, request, view):
        return bool(request.user and isinstance(request.user, Customer))
