from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import Customer

User = get_user_model()


class ConsumerPanelRefactorTests(APITestCase):
    def setUp(self):
        self.user_a = User.objects.create_user(
            username="cust_a@example.com",
            email="cust_a@example.com",
            password="StrongPassword@123",
            first_name="Customer A",
        )
        self.customer_a = Customer.objects.create(user=self.user_a, age=28)

        self.user_b = User.objects.create_user(
            username="cust_b@example.com",
            email="cust_b@example.com",
            password="StrongPassword@123",
            first_name="Customer B",
        )
        self.customer_b = Customer.objects.create(user=self.user_b, age=31)

    def _auth_client(self, user):
        token = str(RefreshToken.for_user(user).access_token)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def test_consumer_routes_and_full_flow_with_isolation(self):
        self._auth_client(self.user_a)

        # 1. Device registration returns api_key once and never exposes api_key_hash
        dev_resp = self.client.post(
            reverse("devices-list"),
            {"device_id": "ESP32_REFACTOR_01", "name": "Home Board"},
            format="json",
        )
        self.assertEqual(dev_resp.status_code, status.HTTP_201_CREATED)
        self.assertIn("api_key", dev_resp.data)
        self.assertNotIn("api_key_hash", dev_resp.data)
        device_pk = dev_resp.data["id"]
        device_key = dev_resp.data["api_key"]

        # 2. Channel creation
        ch_resp = self.client.post(
            reverse("channels-list"),
            {
                "device": device_pk,
                "channel_id": "CH1",
                "channel_number": 1,
                "name": "Living Room Light",
                "is_active": True,
            },
            format="json",
        )
        self.assertEqual(ch_resp.status_code, status.HTTP_201_CREATED)
        channel_pk = ch_resp.data["id"]

        # 3. Appliance creation
        app_resp = self.client.post(
            reverse("appliances-list"),
            {
                "channel": channel_pk,
                "name": "Living Room Light",
                "appliance_type": "Light",
                "rated_power": 12.0,
                "is_controllable": True,
            },
            format="json",
        )
        self.assertEqual(app_resp.status_code, status.HTTP_201_CREATED)

        # 4. Sensor ingestion (local-dev ESP32 behavior preserved) & live monitoring
        self.client.credentials()
        ingest_resp = self.client.post(
            reverse("receive-sensor-data"),
            {
                "device_id": "ESP32_REFACTOR_01",
                "readings": [
                    {
                        "channel_id": "CH1",
                        "data": {"voltage": 230.5, "current": 0.05, "power": 11.5},
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(ingest_resp.status_code, status.HTTP_201_CREATED)

        self._auth_client(self.user_a)
        live_resp = self.client.get(reverse("live-state-list"))
        self.assertEqual(live_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(live_resp.data), 1)
        self.assertEqual(live_resp.data[0]["voltage"], 230.5)

        # 5. Appliance command creation, hardware fetch, and acknowledgement
        cmd_resp = self.client.post(
            reverse("commands-list"),
            {"channel": channel_pk, "command": "on"},
            format="json",
        )
        self.assertEqual(cmd_resp.status_code, status.HTTP_201_CREATED)
        cmd_uuid = cmd_resp.data["command_id"]

        self.client.credentials(HTTP_X_DEVICE_KEY=device_key)
        hw_cmds = self.client.get(
            reverse("get-device-commands"),
            {"device_id": "ESP32_REFACTOR_01"},
        )
        self.assertEqual(hw_cmds.status_code, status.HTTP_200_OK)
        self.assertEqual(len(hw_cmds.data["commands"]), 1)

        ack_resp = self.client.post(
            reverse("acknowledge-device-command"),
            {
                "device_id": "ESP32_REFACTOR_01",
                "command_id": cmd_uuid,
                "result": "completed",
                "power_status": "on",
            },
            format="json",
        )
        self.assertEqual(ack_resp.status_code, status.HTTP_200_OK)

        # 6. Customer ownership isolation
        self._auth_client(self.user_b)
        self.assertEqual(self.client.get(reverse("devices-list")).data, [])
        self.assertEqual(self.client.get(reverse("live-state-list")).data, [])
        forbidden_ch = self.client.post(
            reverse("channels-list"),
            {
                "device": device_pk,
                "channel_id": "CH2",
                "channel_number": 2,
                "name": "Unauthorized",
                "is_active": True,
            },
            format="json",
        )
        self.assertEqual(forbidden_ch.status_code, status.HTTP_400_BAD_REQUEST)
        dev_detail = self.client.get(reverse("devices-detail", args=[device_pk]))
        self.assertEqual(dev_detail.status_code, status.HTTP_404_NOT_FOUND)
