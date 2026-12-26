from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import Customer, Industry
from .models import (
    DailyEnergySummary,
    Device,
    DeviceChannel,
    DeviceCommand,
    MonthlyEnergySummary,
    SensorReading,
)

User = get_user_model()


class ConsumerPanelTests(APITestCase):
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

        # Newly registered device is pending approval: appliance command is blocked
        blocked_cmd = self.client.post(
            reverse("commands-list"),
            {"channel": channel_pk, "command": "on"},
            format="json",
        )
        self.assertEqual(blocked_cmd.status_code, status.HTTP_400_BAD_REQUEST)

        # Customer cannot self-approve or alter approval fields via PATCH
        self.client.patch(
            reverse("devices-detail", args=[device_pk]),
            {"is_industry_approved": True, "approval_status": "approved", "supply_enabled": False},
            format="json",
        )
        device_obj = Device.objects.get(id=device_pk)
        self.assertFalse(device_obj.is_industry_approved)
        self.assertTrue(device_obj.supply_enabled)

        # Once Industry approves the device, customer appliance control works
        ind_user = User.objects.create_user(
            username="central_ind@example.com",
            email="central_ind@example.com",
            password="StrongPassword@123",
            first_name="Central Industry",
        )
        industry = Industry.objects.create(user=ind_user, industry_id="IND_CENTRAL_1")
        self._auth_client(ind_user)
        approve_resp = self.client.post(reverse("industry-devices-approve", args=[device_pk]))
        self.assertEqual(approve_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(approve_resp.data["is_industry_approved"])

        # Customer cannot call Industry device-level STOP/RESTORE endpoints (403)
        self._auth_client(self.user_a)
        self.assertEqual(
            self.client.post(reverse("industry-devices-stop", args=[device_pk])).status_code,
            status.HTTP_403_FORBIDDEN,
        )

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

        # Industry stops device -> ack -> customer appliance commands blocked until restored
        self._auth_client(ind_user)
        stop_resp = self.client.post(reverse("industry-devices-stop", args=[device_pk]))
        self.assertEqual(stop_resp.status_code, status.HTTP_201_CREATED)

        self.client.credentials(HTTP_X_DEVICE_KEY=device_key)
        self.client.post(
            reverse("acknowledge-device-command"),
            {
                "device_id": "ESP32_REFACTOR_01",
                "command_id": stop_resp.data["command_id"],
                "result": "completed",
                "power_status": "off",
            },
            format="json",
        )

        self._auth_client(self.user_a)
        disabled_cmd = self.client.post(
            reverse("commands-list"),
            {"channel": channel_pk, "command": "on"},
            format="json",
        )
        self.assertEqual(disabled_cmd.status_code, status.HTTP_400_BAD_REQUEST)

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

    def test_consumer_sliding_window_independent_channels_dedup_and_reset(self):
        device = Device.objects.create(
            customer=self.customer_a,
            device_id="ESP32_WIN_01",
            name="Window Device",
            api_key_hash="unused",
        )
        ch1 = DeviceChannel.objects.create(
            device=device,
            channel_id="CH1",
            channel_number=1,
            name="Channel 1",
            is_active=True,
        )
        ch2 = DeviceChannel.objects.create(
            device=device,
            channel_id="CH2",
            channel_number=2,
            name="Channel 2",
            is_active=True,
        )

        self.client.credentials()
        base_time = timezone.now() - timedelta(minutes=120)

        for i in range(1, 62):
            ts = (base_time + timedelta(minutes=i)).isoformat()
            resp = self.client.post(
                reverse("receive-sensor-data"),
                {
                    "device_id": "ESP32_WIN_01",
                    "readings": [
                        {
                            "channel_id": "CH1",
                            "timestamp": ts,
                            "data": {"voltage": 230.0, "power": 100.0, "energy": float(i)},
                        }
                    ],
                },
                format="json",
            )
            self.assertEqual(resp.status_code, status.HTTP_201_CREATED)

        self.assertEqual(SensorReading.objects.filter(channel=ch1).count(), 60)
        min_ch1_energy = (
            SensorReading.objects.filter(channel=ch1)
            .order_by("timestamp", "id")
            .values_list("energy", flat=True)
            .first()
        )
        self.assertEqual(min_ch1_energy, 2.0)

        for i in range(1, 6):
            ts = (base_time + timedelta(minutes=i)).isoformat()
            resp = self.client.post(
                reverse("receive-sensor-data"),
                {
                    "device_id": "ESP32_WIN_01",
                    "readings": [
                        {
                            "channel_id": "CH2",
                            "timestamp": ts,
                            "data": {"voltage": 230.0, "power": 50.0, "energy": float(i)},
                        }
                    ],
                },
                format="json",
            )
            self.assertEqual(resp.status_code, status.HTTP_201_CREATED)

        self.assertEqual(SensorReading.objects.filter(channel=ch1).count(), 60)
        self.assertEqual(SensorReading.objects.filter(channel=ch2).count(), 5)

        dup_ts = (base_time + timedelta(minutes=61)).isoformat()
        dup_resp = self.client.post(
            reverse("receive-sensor-data"),
            {
                "device_id": "ESP32_WIN_01",
                "readings": [
                    {
                        "channel_id": "CH1",
                        "timestamp": dup_ts,
                        "data": {"voltage": 230.0, "power": 100.0, "energy": 61.0},
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(dup_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(dup_resp.data["readings_saved"], 0)

        dup_no_ts = self.client.post(
            reverse("receive-sensor-data"),
            {
                "device_id": "ESP32_WIN_01",
                "readings": [
                    {
                        "channel_id": "CH1",
                        "data": {"voltage": 230.0, "power": 100.0, "energy": 61.0},
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(dup_no_ts.status_code, status.HTTP_201_CREATED)

        reset_resp = self.client.post(
            reverse("receive-sensor-data"),
            {
                "device_id": "ESP32_WIN_01",
                "readings": [
                    {
                        "channel_id": "CH1",
                        "data": {"voltage": 230.0, "power": 100.0, "energy": 2.5},
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(reset_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(SensorReading.objects.filter(channel=ch1).count(), 60)

        daily_total = sum(
            DailyEnergySummary.objects.filter(customer=self.customer_a).values_list(
                "total_energy", flat=True
            )
        )
        monthly_total = sum(
            MonthlyEnergySummary.objects.filter(customer=self.customer_a).values_list(
                "total_energy", flat=True
            )
        )
        self.assertAlmostEqual(daily_total, 68.5, places=5)
        self.assertAlmostEqual(monthly_total, 68.5, places=5)

        self._auth_client(self.user_a)
        daily_api = self.client.get(reverse("daily-energy-list"))
        monthly_api = self.client.get(reverse("monthly-energy-list"))
        self.assertEqual(daily_api.status_code, status.HTTP_200_OK)
        self.assertEqual(monthly_api.status_code, status.HTTP_200_OK)
        self.assertAlmostEqual(
            sum(row["total_energy"] for row in daily_api.data), 68.5, places=5
        )
        self.assertAlmostEqual(
            sum(row["total_energy"] for row in monthly_api.data), 68.5, places=5
        )

    def test_industry_user_cannot_access_consumer_endpoints(self):
        ind_user = User.objects.create_user(
            username="ind_only@example.com",
            email="ind_only@example.com",
            password="StrongPassword@123",
            first_name="Ind Only",
        )
        Industry.objects.create(user=ind_user, industry_id="IND_TEST_999")

        self._auth_client(ind_user)
        self.assertEqual(
            self.client.get(reverse("devices-list")).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(reverse("live-state-list")).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(reverse("daily-energy-list")).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_update_ownership_validation_and_negative_checks(self):
        dev_a = Device.objects.create(
            customer=self.customer_a,
            device_id="ESP32_UPD_A",
            name="Device A",
            api_key_hash="unused",
        )
        ch_a = DeviceChannel.objects.create(
            device=dev_a,
            channel_id="CH1",
            channel_number=1,
            name="Channel A1",
            is_active=True,
        )
        dev_b = Device.objects.create(
            customer=self.customer_b,
            device_id="ESP32_UPD_B",
            name="Device B",
            api_key_hash="unused",
        )
        ch_b = DeviceChannel.objects.create(
            device=dev_b,
            channel_id="CH1",
            channel_number=1,
            name="Channel B1",
            is_active=True,
        )

        self._auth_client(self.user_a)

        bad_channel_patch = self.client.patch(
            reverse("channels-detail", args=[ch_a.id]),
            {"device": dev_b.id},
            format="json",
        )
        self.assertEqual(bad_channel_patch.status_code, status.HTTP_400_BAD_REQUEST)

        bad_appliance = self.client.post(
            reverse("appliances-list"),
            {
                "channel": ch_a.id,
                "name": "Heater",
                "appliance_type": "Heater",
                "rated_power": -50.0,
            },
            format="json",
        )
        self.assertEqual(bad_appliance.status_code, status.HTTP_400_BAD_REQUEST)

        good_appliance = self.client.post(
            reverse("appliances-list"),
            {
                "channel": ch_a.id,
                "name": "Heater",
                "appliance_type": "Heater",
                "rated_power": 1200.0,
            },
            format="json",
        )
        self.assertEqual(good_appliance.status_code, status.HTTP_201_CREATED)
        appliance_id = good_appliance.data["id"]

        bad_app_patch = self.client.patch(
            reverse("appliances-detail", args=[appliance_id]),
            {"channel": ch_b.id},
            format="json",
        )
        self.assertEqual(bad_app_patch.status_code, status.HTTP_400_BAD_REQUEST)

        bad_threshold = self.client.post(
            reverse("thresholds-list"),
            {"appliance": appliance_id, "max_power": -10.0},
            format="json",
        )
        self.assertEqual(bad_threshold.status_code, status.HTTP_400_BAD_REQUEST)

        post_alert = self.client.post(
            reverse("alerts-list"),
            {"is_read": True},
            format="json",
        )
        self.assertEqual(post_alert.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

        empty_command = DeviceCommand(command=DeviceCommand.Command.OFF)
        with self.assertRaises(ValidationError):
            empty_command.clean()
