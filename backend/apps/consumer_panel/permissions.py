from rest_framework import permissions

from apps.accounts.models import Customer


class IsCustomerUser(permissions.BasePermission):
    """Allow access only to authenticated users who have a Customer profile."""

    message = "Only authenticated customer users can access consumer APIs."

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        return Customer.objects.filter(user=request.user).exists()
