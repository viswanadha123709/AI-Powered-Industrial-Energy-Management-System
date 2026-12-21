from django.shortcuts import get_object_or_404
from rest_framework import permissions, viewsets
from rest_framework.permissions import IsAuthenticated

from apps.accounts.models import Industry

from ..models import Producer


class IsIndustryUser(permissions.BasePermission):
    message = "Only authenticated industry users can access producer APIs."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and Industry.objects.filter(user=request.user).exists()
        )


class ProducerBaseViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated, IsIndustryUser]

    def get_industry(self):
        return get_object_or_404(
            Industry,
            user=self.request.user,
        )

    def get_producer(self):
        return get_object_or_404(
            Producer,
            industry=self.get_industry(),
        )
