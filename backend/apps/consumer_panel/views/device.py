import secrets

from django.contrib.auth.hashers import make_password
from rest_framework import status
from rest_framework.response import Response

from apps.accounts.models import get_central_industry

from ..models import Device
from ..serializers import DeviceSerializer
from .base import ConsumerBaseViewSet


class DeviceViewSet(ConsumerBaseViewSet):
    serializer_class = DeviceSerializer

    def get_queryset(self):
        return Device.objects.filter(
            customer=self.get_customer()
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        api_key = secrets.token_urlsafe(32)
        customer = self.get_customer()
        industry = serializer.validated_data.get("industry") or customer.industry or get_central_industry()

        device = serializer.save(
            customer=customer,
            industry=industry,
            api_key_hash=make_password(api_key),
        )

        data = self.get_serializer(device).data
        data["api_key"] = api_key

        return Response(
            data,
            status=status.HTTP_201_CREATED
        )
