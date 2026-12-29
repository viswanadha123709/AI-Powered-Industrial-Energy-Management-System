from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import Customer, Industry
from .models import (
    ChannelLiveState,
    DailyEnergySummary,
    Device,
    DeviceChannel,
    DeviceCommand,
    DeviceLiveState,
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

        self.client.credentials(HTTP_X_DEVICE_KEY=device_key)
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

        # Missing/wrong X-Device-Key rejected with 401
        self.client.credentials()
        unauth_ingest = self.client.post(
            reverse("receive-sensor-data"),
            {
                "device_id": "ESP32_REFACTOR_01",
                "device_energy": {"total_energy": 1.0},
            },
            format="json",
        )
        self.assertEqual(unauth_ingest.status_code, status.HTTP_401_UNAUTHORIZED)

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

    def test_two_level_cumulative_energy_sync_disconnection_reset_and_isolation(self):
        dev1_key = "key-device-1"
        device1 = Device.objects.create(
            customer=self.customer_a,
            device_id="ESP32_WIN_01",
            name="Main Home Board",
            api_key_hash=make_password(dev1_key),
        )
        ch1 = DeviceChannel.objects.create(
            device=device1,
            channel_id="CH1",
            channel_number=1,
            name="Light",
            is_active=True,
        )
        ch2 = DeviceChannel.objects.create(
            device=device1,
            channel_id="CH2",
            channel_number=2,
            name="Fan",
            is_active=True,
        )

        # Second device for same customer
        dev2_key = "key-device-2"
        device2 = Device.objects.create(
            customer=self.customer_a,
            device_id="ESP32_GARAGE_02",
            name="Garage Board",
            api_key_hash=make_password(dev2_key),
        )

        self.client.credentials(HTTP_X_DEVICE_KEY=dev1_key)
        base_time = timezone.now() - timedelta(minutes=120)

        # 61 readings on CH1 -> keeps latest 60 in SensorReading & stores cumulative energy in ChannelLiveState
        for i in range(1, 62):
            ts = (base_time + timedelta(minutes=i)).isoformat()
            resp = self.client.post(
                reverse("receive-sensor-data"),
                {
                    "device_id": "ESP32_WIN_01",
                    "sequence_number": i,
                    "meter_generation": "generation_1",
                    "timestamp": ts,
                    "device_energy": {
                        "total_energy": float(i) + 40.0,
                        "voltage": 230.0,
                        "current": 4.0,
                        "power": 920.0,
                        "power_factor": 0.99,
                    },
                    "channels": [
                        {
                            "channel_id": "CH1",
                            "energy": float(i),
                            "voltage": 230.0,
                            "current": 0.43,
                            "power": 100.0,
                            "power_factor": 1.0,
                        }
                    ],
                },
                format="json",
            )
            self.assertEqual(resp.status_code, status.HTTP_201_CREATED)

        self.assertEqual(SensorReading.objects.filter(channel=ch1).count(), 60)
        dev1_live = DeviceLiveState.objects.get(device=device1)
        ch1_live = ChannelLiveState.objects.get(channel=ch1)
        # Main device cumulative energy is independent of channel sum (101.0 vs 61.0)
        self.assertAlmostEqual(dev1_live.energy, 101.0, places=4)
        self.assertAlmostEqual(ch1_live.energy, 61.0, places=4)

        # Second channel CH2 updates independently
        ts_ch2 = (base_time + timedelta(minutes=62)).isoformat()
        ch2_resp = self.client.post(
            reverse("receive-sensor-data"),
            {
                "device_id": "ESP32_WIN_01",
                "timestamp": ts_ch2,
                "channels": [
                    {
                        "channel_id": "CH2",
                        "sequence_number": 1,
                        "meter_generation": "generation_1",
                        "energy": 5.2,
                        "voltage": 230.0,
                        "current": 1.2,
                        "power": 276.0,
                        "power_factor": 0.98,
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(ch2_resp.status_code, status.HTTP_201_CREATED)
        self.assertAlmostEqual(ChannelLiveState.objects.get(channel=ch2).energy, 5.2, places=4)

        # Internet disconnection & reconnection: main meter jumps 101.0 -> 109.25 kWh without loss
        reconnect_ts = (base_time + timedelta(minutes=90)).isoformat()
        reconnect_resp = self.client.post(
            reverse("receive-sensor-data"),
            {
                "device_id": "ESP32_WIN_01",
                "sequence_number": 70,
                "meter_generation": "generation_1",
                "timestamp": reconnect_ts,
                "device_energy": {"total_energy": 109.25, "voltage": 231.0, "power": 1000.0},
                "channels": [{"channel_id": "CH1", "energy": 64.5, "power": 110.0}],
            },
            format="json",
        )
        self.assertEqual(reconnect_resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(reconnect_resp.data["device_energy_updated"])
        self.assertAlmostEqual(DeviceLiveState.objects.get(device=device1).energy, 109.25, places=4)
        self.assertAlmostEqual(ChannelLiveState.objects.get(channel=ch1).energy, 64.5, places=4)

        # Duplicate sequence_number rejected cleanly without changing energy
        dup_resp = self.client.post(
            reverse("receive-sensor-data"),
            {
                "device_id": "ESP32_WIN_01",
                "sequence_number": 70,
                "meter_generation": "generation_1",
                "timestamp": reconnect_ts,
                "device_energy": {"total_energy": 120.0},
                "channels": [{"channel_id": "CH1", "energy": 80.0}],
            },
            format="json",
        )
        self.assertEqual(dup_resp.status_code, status.HTTP_201_CREATED)
        self.assertFalse(dup_resp.data["device_energy_updated"])
        self.assertEqual(dup_resp.data["channels_updated"], 0)
        self.assertAlmostEqual(DeviceLiveState.objects.get(device=device1).energy, 109.25, places=4)

        # Out-of-order / stale lower energy in same generation rejected
        stale_ts = (base_time + timedelta(minutes=80)).isoformat()
        stale_resp = self.client.post(
            reverse("receive-sensor-data"),
            {
                "device_id": "ESP32_WIN_01",
                "sequence_number": 65,
                "meter_generation": "generation_1",
                "timestamp": stale_ts,
                "device_energy": {"total_energy": 103.0},
                "channels": [{"channel_id": "CH1", "energy": 60.0}],
            },
            format="json",
        )
        self.assertFalse(stale_resp.data["device_energy_updated"])
        self.assertAlmostEqual(DeviceLiveState.objects.get(device=device1).energy, 109.25, places=4)
        self.assertAlmostEqual(ChannelLiveState.objects.get(channel=ch1).energy, 64.5, places=4)

        # ESP32 restart in same generation (energy preserved in NVS and continues increasing)
        restart_ts = (base_time + timedelta(minutes=95)).isoformat()
        restart_resp = self.client.post(
            reverse("receive-sensor-data"),
            {
                "device_id": "ESP32_WIN_01",
                "meter_generation": "generation_1",
                "timestamp": restart_ts,
                "device_energy": {"total_energy": 110.5, "voltage": 230.0},
            },
            format="json",
        )
        self.assertTrue(restart_resp.data["device_energy_updated"])
        self.assertAlmostEqual(DeviceLiveState.objects.get(device=device1).energy, 110.5, places=4)

        # Explicit meter reset on CH1 with restarted sequence_number=1 accepted; device1 stays generation_1
        reset_ts = (base_time + timedelta(minutes=100)).isoformat()
        reset_resp = self.client.post(
            reverse("receive-sensor-data"),
            {
                "device_id": "ESP32_WIN_01",
                "timestamp": reset_ts,
                "channels": [
                    {
                        "channel_id": "CH1",
                        "meter_generation": "generation_2",
                        "sequence_number": 1,
                        "energy": 0.4,
                        "power": 95.0,
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(reset_resp.data["channels_updated"], 1)
        ch1_after_reset = ChannelLiveState.objects.get(channel=ch1)
        self.assertEqual(ch1_after_reset.meter_generation, "generation_2")
        self.assertEqual(ch1_after_reset.last_sequence_number, 1)
        self.assertAlmostEqual(ch1_after_reset.energy, 0.4, places=4)
        self.assertEqual(DeviceLiveState.objects.get(device=device1).meter_generation, "generation_1")

        # Second device belonging to same customer keeps independent DeviceLiveState
        self.client.credentials(HTTP_X_DEVICE_KEY=dev2_key)
        dev2_resp = self.client.post(
            reverse("receive-sensor-data"),
            {
                "device_id": "ESP32_GARAGE_02",
                "sequence_number": 1,
                "device_energy": {"total_energy": 25.75, "voltage": 229.0, "power": 500.0},
            },
            format="json",
        )
        self.assertEqual(dev2_resp.status_code, status.HTTP_201_CREATED)
        self.assertAlmostEqual(DeviceLiveState.objects.get(device=device2).energy, 25.75, places=4)

        # Old DailyEnergySummary / MonthlyEnergySummary are NOT updated by hardware ingestion
        self.assertEqual(DailyEnergySummary.objects.filter(customer=self.customer_a).count(), 0)
        self.assertEqual(MonthlyEnergySummary.objects.filter(customer=self.customer_a).count(), 0)

        # Customer A sees both DeviceLiveState records; Customer B sees none
        self._auth_client(self.user_a)
        dev_live_api = self.client.get(reverse("device-live-state-list"))
        self.assertEqual(dev_live_api.status_code, status.HTTP_200_OK)
        self.assertEqual(len(dev_live_api.data), 2)

        self._auth_client(self.user_b)
        self.assertEqual(self.client.get(reverse("device-live-state-list")).data, [])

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
