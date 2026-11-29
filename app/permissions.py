from rest_framework.permissions import BasePermission


def is_admin(user) -> bool:
    """True iff the user is a superuser or has role 'admin'.

    Treat superusers as admins everywhere so a freshly created superuser can
    manage the app without needing a role field updated. Mirrors the
    User.save() override in models.py.
    """
    if not user or not user.is_authenticated:
        return False
    return bool(getattr(user, "is_superuser", False) or getattr(user, "role", None) == "admin")


def has_role(user, *roles: str) -> bool:
    """True iff the user is authenticated and has one of `roles`.

    Superusers pass every role check (consistent with is_admin).
    """
    if not user or not user.is_authenticated:
        return False
    if getattr(user, "is_superuser", False):
        return True
    return getattr(user, "role", None) in roles


class IsAdmin(BasePermission):
    def has_permission(self, request, view):
        return is_admin(request.user)


class IsAdminOrAuditor(BasePermission):
    def has_permission(self, request, view):
        return has_role(request.user, "admin", "auditor")


class IsAdminOrTechnician(BasePermission):
    def has_permission(self, request, view):
        return has_role(request.user, "admin", "technician")