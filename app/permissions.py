from rest_framework.permissions import BasePermission

def is_admin(user):
    if not user or not user.is_authenticated:
        return False
    return user.is_superuser or user.role == "admin"


def has_role(user, *roles):
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    return user.role in roles


class IsAdmin(BasePermission):
    def has_permission(self, request, view):
        return is_admin(request.user)


class IsAdminOrAuditor(BasePermission):
    def has_permission(self, request, view):
        return has_role(request.user, "admin", "auditor")


class IsAdminOrTechnician(BasePermission):
    def has_permission(self, request, view):
        return has_role(request.user, "admin", "technician")