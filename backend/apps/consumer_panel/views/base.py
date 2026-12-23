from django.shortcuts import get_object_or_404
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from apps.accounts.models import Customer

from ..permissions import IsCustomerUser


def get_customer_for_user(user):
    """Return the Customer profile for the logged-in user, or raise 404."""
    return get_object_or_404(Customer, user=user)


class ConsumerBaseViewSet(viewsets.ModelViewSet):
    """Base ViewSet for consumer APIs that support create, read, update, and delete."""

    permission_classes = [IsAuthenticated, IsCustomerUser]

    def get_customer(self):
        return get_customer_for_user(self.request.user)


class ConsumerReadOnlyViewSet(viewsets.ReadOnlyModelViewSet):
    """Base ViewSet for read-only consumer APIs (readings, live state, faults, summaries)."""

    permission_classes = [IsAuthenticated, IsCustomerUser]

    def get_customer(self):
        return get_customer_for_user(self.request.user)
