from rest_framework import permissions

from apps.accounts.models import Industry


class IsIndustryUser(permissions.BasePermission):
    """Allow access only to authenticated users who have an Industry profile."""

    message = "Only authenticated industry users can access producer APIs."

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        return Industry.objects.filter(user=request.user).exists()
