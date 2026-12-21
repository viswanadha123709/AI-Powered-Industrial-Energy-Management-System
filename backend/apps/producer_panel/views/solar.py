from rest_framework.exceptions import PermissionDenied

from ..models import SolarPanel, SolarReading
from ..serializers import SolarPanelSerializer, SolarReadingSerializer
from .base import ProducerBaseViewSet


class SolarPanelViewSet(ProducerBaseViewSet):
    serializer_class = SolarPanelSerializer

    def get_queryset(self):
        return SolarPanel.objects.filter(
            producer=self.get_producer(),
        )

    def perform_create(self, serializer):
        serializer.save(producer=self.get_producer())

    def perform_update(self, serializer):
        serializer.save(producer=self.get_producer())


class SolarReadingViewSet(ProducerBaseViewSet):
    serializer_class = SolarReadingSerializer

    def get_queryset(self):
        return SolarReading.objects.filter(
            solar_panel__producer=self.get_producer(),
        ).select_related("solar_panel")

    def _validate_solar_panel_ownership(self, solar_panel):
        if solar_panel.producer != self.get_producer():
            raise PermissionDenied(
                "This solar panel does not belong to your producer account."
            )

    def perform_create(self, serializer):
        self._validate_solar_panel_ownership(serializer.validated_data["solar_panel"])
        serializer.save()

    def perform_update(self, serializer):
        solar_panel = serializer.validated_data.get(
            "solar_panel",
            serializer.instance.solar_panel,
        )
        self._validate_solar_panel_ownership(solar_panel)
        serializer.save()
