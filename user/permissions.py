from rest_framework.permissions import BasePermission

class IsSuperUser(BasePermission):
    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and u.is_superuser)

def require_roles(*roles: str):
    """Использование: permission_classes=[require_roles('admin', 'manager', 'user')]"""
    roles = set(roles)
    class _RequireRoles(BasePermission):
        def has_permission(self, request, view):
            u = request.user
            if not (u and u.is_authenticated):
                return False
            if u.is_superuser:
                return True
            user_roles = set(u.groups.values_list('name', flat=True))
            return bool(user_roles & roles)
    return _RequireRoles