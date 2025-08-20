from rest_framework import permissions
from rest_framework.exceptions import PermissionDenied

class HasRolePermission(permissions.BasePermission):
    """
    Check if the user has any of the specified roles.
    Usage:
        @permission_classes([HasRolePermission(['admin', 'manager'])])
    """
    def __init__(self, allowed_roles):
        self.allowed_roles = allowed_roles

    def has_permission(self, request, view):
        # Allow read-only access for unauthenticated users if needed
        if not request.user or not request.user.is_authenticated:
            return False
            
        # Superusers have all permissions
        if request.user.is_superuser:
            return True
            
        # Check if user's role is in the allowed roles
        return request.user.role in self.allowed_roles


class HasPermission(permissions.BasePermission):
    """
    Check if the user has the specified permission.
    Usage:
        @permission_classes([HasPermission('can_manage_users')])
    """
    def __init__(self, permission_name):
        self.permission_name = permission_name

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
            
        if request.user.is_superuser:
            return True
            
        try:
            # Check if the user has the specific permission
            permission = getattr(request.user.permission, self.permission_name, False)
            return bool(permission)
        except request.user._meta.model.permission.RelatedObjectDoesNotExist:
            return False


class HasWarehouseAccess(permissions.BasePermission):
    """
    Check if the user has access to the specified warehouse.
    Warehouse managers can only access their assigned warehouse.
    Admins can access all warehouses.
    """
    def has_object_permission(self, request, view, obj):
        user = request.user
        
        # Allow all actions for admins and superusers
        if user.is_admin or user.is_superuser:
            return True
            
        # For warehouse managers, check if they're assigned to this warehouse
        if user.is_warehouse_manager:
            # If the object is a warehouse, check direct assignment
            if hasattr(obj, 'warehouse_id'):
                return obj.warehouse_id == user.assigned_warehouse_id
            # If the object has a warehouse field, check that
            elif hasattr(obj, 'warehouse'):
                return obj.warehouse_id == user.assigned_warehouse_id
            # If the object is the warehouse itself
            elif hasattr(obj, 'id'):
                return obj.id == user.assigned_warehouse_id
                
        # For other roles, check if they have the required permission
        required_permission = getattr(view, 'required_permission', None)
        if required_permission and hasattr(user, 'permission'):
            try:
                return getattr(user.permission, required_permission, False)
            except user._meta.model.permission.RelatedObjectDoesNotExist:
                return False
                
        return False
