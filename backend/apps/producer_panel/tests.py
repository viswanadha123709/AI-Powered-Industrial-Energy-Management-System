from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import Customer, Industry
from apps.consumer_panel.models import (
    Appliance,
    ChannelLiveState,
    Device,
    DeviceChannel,
    DeviceCommand,
    DeviceLiveState,
)

from .models import BatteryReading

User = get_user_model()


class IndustryPanelTests(APITestCase):
    def setUp(self):
        self.ind_user = User.objects.create_user(
            username="central_ind@example.com",
            email="central_ind@example.com",
            password="IndustryPass@123",
            first_name="Central IEMS Industry",
        )
        self.industry = Industry.objects.create(
            user=self.ind_user,
            industry_id="IND_CENTRAL",
        )

        self.cust_user_a = User.objects.create_user(
            username="cust_a@example.com",
            email="cust_a@example.com",
            password="CustomerPass@123",
            first_name="Ravi",
        )
        self.customer_a = Customer.objects.create(
            user=self.cust_user_a,
            industry=self.industry,
            age=25,
        )

        self.cust_user_b = User.objects.create_user(
            username="cust_b@example.com",
            email="cust_b@example.com",
            password="CustomerPass@123",
            first_name="Sita",
        )
        self.customer_b = Customer.objects.create(
            user=self.cust_user_b,
            industry=self.industry,
            age=29,
        )

    def _login_and_auth(self, email, password):
        self.client.credentials()
        resp = self.client.post(
            "/api/accounts/login/",
            {"email": email, "password": password},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        token = resp.data["tokens"]["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        return resp

    def test_battery_live_monitoring_and_role_permissions(self):
        self.assertEqual(
            self.client.get(reverse("batteries-list")).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        # Customer user cannot access any Industry APIs (403)
        self._login_and_auth("cust_a@example.com", "CustomerPass@123")
        self.assertEqual(
            self.client.get(reverse("batteries-list")).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(reverse("industry-devices-list")).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(reverse("industry-consumers-list")).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Central Industry automatically gets its Producer profile and monitors live Battery
        self._login_and_auth("central_ind@example.com", "IndustryPass@123")
        bat_resp = self.client.post(
            reverse("batteries-list"),
            {"name": "Main LFP Bank", "capacity": 100.0, "is_active": True},
            format="json",
        )
        self.assertEqual(bat_resp.status_code, status.HTTP_201_CREATED)
        battery_id = bat_resp.data["id"]

        r1 = self.client.post(
            reverse("battery-readings-list"),
            {
                "battery": battery_id,
                "voltage": 48.2,
                "current": 12.0,
                "power": 0.58,
                "battery_percentage": 60.0,
                "stored_energy": 60.0,
                "status": "charging",
            },
            format="json",
        )
        self.assertEqual(r1.status_code, status.HTTP_201_CREATED)

        r2 = self.client.post(
            reverse("battery-readings-list"),
            {
                "battery": battery_id,
                "voltage": 49.0,
                "current": 8.0,
                "power": 0.39,
                "battery_percentage": 75.5,
                "stored_energy": 75.5,
                "status": "discharging",
            },
            format="json",
        )
        self.assertEqual(r2.status_code, status.HTTP_201_CREATED)
        self.assertEqual(BatteryReading.objects.filter(battery_id=battery_id).count(), 1)

    def test_single_industry_monitors_all_consumers_approves_and_controls_devices(self):
        # Customer A registers ESP001 with channel + appliance + live state
        self._login_and_auth("cust_a@example.com", "CustomerPass@123")
        dev_a_resp = self.client.post(
            reverse("devices-list"),
            {"device_id": "ESP001", "name": "Ravi Home Board"},
            format="json",
        )
        self.assertEqual(dev_a_resp.status_code, status.HTTP_201_CREATED)
        self.assertFalse(dev_a_resp.data["is_industry_approved"])
        self.assertEqual(dev_a_resp.data["approval_status"], "pending")
        dev_a_pk = dev_a_resp.data["id"]
        dev_a_key = dev_a_resp.data["api_key"]

        ch_a = DeviceChannel.objects.create(
            device_id=dev_a_pk,
            channel_id="CH1",
            channel_number=1,
            name="Fan Channel",
            is_active=True,
        )
        Appliance.objects.create(
            customer=self.customer_a,
            channel=ch_a,
            name="Cooling Fan",
            appliance_type="Fan",
            rated_power=75.0,
            is_controllable=True,
        )
        ChannelLiveState.objects.create(
            channel=ch_a,
            voltage=230.0,
            current=0.33,
            power=75.9,
            energy=1.5,
        )
        DeviceLiveState.objects.create(
            device_id=dev_a_pk,
            voltage=230.0,
            current=4.2,
            power=966.0,
            energy=108.25,
            power_factor=0.99,
        )

        # Customer B registers ESP002
        self._login_and_auth("cust_b@example.com", "CustomerPass@123")
        dev_b_resp = self.client.post(
            reverse("devices-list"),
            {"device_id": "ESP002", "name": "Sita Shop Board"},
            format="json",
        )
        self.assertEqual(dev_b_resp.status_code, status.HTTP_201_CREATED)
        dev_b_pk = dev_b_resp.data["id"]

        # Central Industry sees ALL consumers and ALL devices
        self._login_and_auth("central_ind@example.com", "IndustryPass@123")
        consumers_resp = self.client.get(reverse("industry-consumers-list"))
        self.assertEqual(consumers_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(consumers_resp.data), 2)

        overview_resp = self.client.get(reverse("industry-devices-overview"))
        self.assertEqual(overview_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(overview_resp.data["total_consumers"], 2)
        self.assertEqual(overview_resp.data["total_devices"], 2)
        self.assertEqual(overview_resp.data["unapproved_devices"], 2)

        devices_resp = self.client.get(reverse("industry-devices-list"))
        self.assertEqual(devices_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(devices_resp.data), 2)

        # Device detail exposes consumer side-panel info, main cumulative kWh, and read-only channels/appliances
        detail_resp = self.client.get(reverse("industry-devices-detail", args=[dev_a_pk]))
        self.assertEqual(detail_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_resp.data["consumer"]["email"], "cust_a@example.com")
        self.assertEqual(detail_resp.data["device_live_state"]["energy"], 108.25)
        self.assertEqual(detail_resp.data["channels"][0]["live_state"]["energy"], 1.5)
        self.assertEqual(detail_resp.data["channels"][0]["appliance"]["name"], "Cooling Fan")

        # Industry CANNOT issue STOP on unapproved device
        unapproved_stop = self.client.post(reverse("industry-devices-stop", args=[dev_a_pk]))
        self.assertEqual(unapproved_stop.status_code, status.HTTP_400_BAD_REQUEST)

        # Industry CANNOT operate consumer appliance endpoints (403)
        self.assertEqual(
            self.client.post(
                reverse("commands-list"),
                {"channel": ch_a.id, "command": "on"},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Industry approves ESP001 and rejects ESP002
        approve_resp = self.client.post(reverse("industry-devices-approve", args=[dev_a_pk]))
        self.assertEqual(approve_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(approve_resp.data["is_industry_approved"])
        self.assertEqual(approve_resp.data["approval_status"], "approved")

        reject_resp = self.client.post(reverse("industry-devices-reject", args=[dev_b_pk]))
        self.assertEqual(reject_resp.status_code, status.HTTP_200_OK)
        self.assertFalse(reject_resp.data["is_industry_approved"])
        self.assertEqual(reject_resp.data["approval_status"], "rejected")

        # Industry issues STOP on approved ESP001 -> pending until ESP32 ack
        stop_resp = self.client.post(reverse("industry-devices-stop", args=[dev_a_pk]))
        self.assertEqual(stop_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(stop_resp.data["status"], DeviceCommand.Status.PENDING)

        before_ack = self.client.get(reverse("industry-devices-detail", args=[dev_a_pk]))
        self.assertTrue(before_ack.data["supply_enabled"])
        self.assertEqual(before_ack.data["power_status"], "unknown")

        # ESP32 polls and acknowledges STOP
        self.client.credentials(HTTP_X_DEVICE_KEY=dev_a_key)
        hw_cmds = self.client.get(reverse("get-device-commands"), {"device_id": "ESP001"})
        self.assertEqual(len(hw_cmds.data["commands"]), 1)
        self.assertEqual(hw_cmds.data["commands"][0]["target"], "device")

        ack_resp = self.client.post(
            reverse("acknowledge-device-command"),
            {
                "device_id": "ESP001",
                "command_id": stop_resp.data["command_id"],
                "result": "completed",
                "message": "Main relay opened",
                "power_status": "off",
            },
            format="json",
        )
        self.assertEqual(ack_resp.status_code, status.HTTP_200_OK)

        # Industry now sees supply_enabled=False and power_status='off'
        self._login_and_auth("central_ind@example.com", "IndustryPass@123")
        after_stop = self.client.get(reverse("industry-devices-detail", args=[dev_a_pk]))
        self.assertFalse(after_stop.data["supply_enabled"])
        self.assertEqual(after_stop.data["power_status"], "off")

        # Consumer cannot operate Cooling Fan while supply_enabled=False
        self._login_and_auth("cust_a@example.com", "CustomerPass@123")
        blocked_fan = self.client.post(
            reverse("commands-list"),
            {"channel": ch_a.id, "command": "on"},
            format="json",
        )
        self.assertEqual(blocked_fan.status_code, status.HTTP_400_BAD_REQUEST)

        # Industry issues RESTORE -> ESP32 acks -> Consumer can operate Cooling Fan again
        self._login_and_auth("central_ind@example.com", "IndustryPass@123")
        restore_resp = self.client.post(reverse("industry-devices-restore", args=[dev_a_pk]))
        self.assertEqual(restore_resp.status_code, status.HTTP_201_CREATED)

        self.client.credentials(HTTP_X_DEVICE_KEY=dev_a_key)
        self.client.post(
            reverse("acknowledge-device-command"),
            {
                "device_id": "ESP001",
                "command_id": restore_resp.data["command_id"],
                "result": "completed",
                "power_status": "on",
            },
            format="json",
        )

        self._login_and_auth("cust_a@example.com", "CustomerPass@123")
        restored_fan = self.client.post(
            reverse("commands-list"),
            {"channel": ch_a.id, "command": "on"},
            format="json",
        )
        self.assertEqual(restored_fan.status_code, status.HTTP_201_CREATED)
