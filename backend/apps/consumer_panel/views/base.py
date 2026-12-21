from django.shortcuts import get_object_or_404
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from apps.accounts.models import Customer


class ConsumerBaseViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]

    def get_customer(self):
        return get_object_or_404(
            Customer,
            user=self.request.user
        )
