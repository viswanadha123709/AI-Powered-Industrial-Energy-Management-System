from django.shortcuts import get_object_or_404
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from apps.accounts.models import Industry

from ..models import Producer
from ..permissions import IsIndustryUser


def get_industry_for_user(user):
    """Return the Industry profile for the logged-in user, or 404."""
    return get_object_or_404(Industry, user=user)


def get_producer_for_user(user):
    """Return the single Producer profile linked to the Industry, creating it if missing."""
    industry = get_industry_for_user(user)
    producer, _ = Producer.objects.get_or_create(
        industry=industry,
        defaults={"name": industry.user.first_name or industry.industry_id},
    )
    return producer


class ProducerBaseViewSet(viewsets.ModelViewSet):
    """Base ViewSet for editable industry/producer endpoints."""

    permission_classes = [IsAuthenticated, IsIndustryUser]

    def get_industry(self):
        return get_industry_for_user(self.request.user)

    def get_producer(self):
        return get_producer_for_user(self.request.user)


class ProducerReadOnlyBaseViewSet(viewsets.ReadOnlyModelViewSet):
    """Base ViewSet for read-only industry/producer endpoints."""

    permission_classes = [IsAuthenticated, IsIndustryUser]

    def get_industry(self):
        return get_industry_for_user(self.request.user)

    def get_producer(self):
        return get_producer_for_user(self.request.user)
