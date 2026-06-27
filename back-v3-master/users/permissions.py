# users/permissions.py
from rest_framework import permissions

class IsOwner(permissions.BasePermission):
    """Restrict actions to the user themselves (e.g., edit own profile prefs)."""
    def has_object_permission(self, request, view, obj):
        return obj == request.user
    
    def has_permission(self, request, view):
        """Allow access if user is authenticated (for profile view which doesn't have an object)."""
        return request.user and request.user.is_authenticated