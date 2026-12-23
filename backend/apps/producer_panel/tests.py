from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import Customer, Industry
from apps.consumer_panel.models import Device, DeviceCommand

from .models import BatteryReading

User = get_user_model()


class IndustryPanelTests(APITestCase):
    def setUp(self):
        self.ind_user_a = User.objects.create_user(
            username="ind_a@example.com",
            email="ind_a@example.com",
            password="IndustryPass@123",
            first_name="Industry A",
        )
        self.industry_a = Industry.objects.create(
            user=self.ind_user_a,
            industry_id="IND_A_001",
        )

        self.ind_user_b = User.objects.create_user(
            username="ind_b@example.com",
            email="ind_b@example.com",
            password="IndustryPass@123",
            first_name="Industry B",
        )
        self.industry_b = Industry.objects.create(
            user=self.ind_user_b,
            industry_id="IND_B_002",
        )

        self.cust_user = User.objects.create_user(
            username="cust@example.com",
            email="cust@example.com",
            password="CustomerPass@123",
            first_name="Ravi",
        )
        self.customer = Customer.objects.create(user=self.cust_user, age=25)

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

    def test_battery_live_monitoring_and_industry_isolation(self):
        # Unauthenticated request returns 401
        self.assertEqual(
            self.client.get(reverse("batteries-list")).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        # Customer user cannot access Industry APIs (403)
        self._login_and_auth("cust@example.com", "CustomerPass@123")
        self.assertEqual(
            self.client.get(reverse("batteries-list")).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(reverse("industry-devices-list")).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Industry A creates Producer & Battery
        self._login_and_auth("ind_a@example.com", "IndustryPass@123")
        prod_resp = self.client.post(
            reverse("producers-list"),
            {"name": "Industry A Storage"},
            format="json",
        )
        self.assertEqual(prod_resp.status_code, status.HTTP_201_CREATED)

        bad_bat = self.client.post(
            reverse("batteries-list"),
            {"name": "Bad", "capacity": -10.0, "is_active": True},
            format="json",
        )
        self.assertEqual(bad_bat.status_code, status.HTTP_400_BAD_REQUEST)

        bat_resp = self.client.post(
            reverse("batteries-list"),
            {"name": "Main LFP Bank", "capacity": 100.0, "is_active": True},
            format="json",
        )
        self.assertEqual(bat_resp.status_code, status.HTTP_201_CREATED)
        self.assertIsNone(bat_resp.data["latest_reading"])
        battery_id = bat_resp.data["id"]

        # Invalid percentage rejected
        bad_read = self.client.post(
            reverse("battery-readings-list"),
            {
                "battery": battery_id,
                "voltage": 48.0,
                "current": 10.0,
                "power": 0.48,
                "battery_percentage": 105.0,
                "stored_energy": 50.0,
                "status": "charging",
            },
            format="json",
        )
        self.assertEqual(bad_read.status_code, status.HTTP_400_BAD_REQUEST)

        # First reading establishes initial battery state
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

        # Second reading updates live battery state without keeping history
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

        bat_list = self.client.get(reverse("batteries-list"))
        self.assertEqual(bat_list.status_code, status.HTTP_200_OK)
        self.assertEqual(len(bat_list.data), 1)
        self.assertEqual(bat_list.data[0]["latest_reading"]["battery_percentage"], 75.5)
        self.assertEqual(bat_list.data[0]["latest_reading"]["status"], "discharging")

        # Industry B cannot see or post readings to Industry A's battery
        self._login_and_auth("ind_b@example.com", "IndustryPass@123")
        self.client.post(
            reverse("producers-list"),
            {"name": "Industry B Storage"},
            format="json",
        )
        self.assertEqual(self.client.get(reverse("batteries-list")).data, [])
        self.assertEqual(
            self.client.get(reverse("batteries-detail", args=[battery_id])).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        hijack = self.client.post(
            reverse("battery-readings-list"),
            {
                "battery": battery_id,
                "voltage": 48.0,
                "current": 5.0,
                "power": 0.24,
                "battery_percentage": 50.0,
                "stored_energy": 50.0,
                "status": "idle",
            },
            format="json",
        )
        self.assertEqual(hijack.status_code, status.HTTP_403_FORBIDDEN)

    def test_consumer_device_monitoring_and_power_control_workflow(self):
        # Customer registers a device linked to Industry A via industry_id
        self._login_and_auth("cust@example.com", "CustomerPass@123")
        dev_a_resp = self.client.post(
            reverse("devices-list"),
            {
                "device_id": "ESP32_IND_A_01",
                "name": "Consumer Feeder A",
                "industry_id": "IND_A_001",
            },
            format="json",
        )
        self.assertEqual(dev_a_resp.status_code, status.HTTP_201_CREATED)
        dev_a_pk = dev_a_resp.data["id"]
        dev_a_key = dev_a_resp.data["api_key"]

        # Customer registers a second device linked to Industry B
        dev_b_resp = self.client.post(
            reverse("devices-list"),
            {
                "device_id": "ESP32_IND_B_01",
                "name": "Consumer Feeder B",
                "industry_id": "IND_B_002",
            },
            format="json",
        )
        self.assertEqual(dev_b_resp.status_code, status.HTTP_201_CREATED)
        dev_b_pk = dev_b_resp.data["id"]

        # Industry A sees only its own registered device
        self._login_and_auth("ind_a@example.com", "IndustryPass@123")
        devices_resp = self.client.get(reverse("industry-devices-list"))
        self.assertEqual(devices_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(devices_resp.data), 1)
        self.assertEqual(devices_resp.data[0]["device_id"], "ESP32_IND_A_01")
        self.assertEqual(devices_resp.data[0]["power_status"], "unknown")
        self.assertEqual(devices_resp.data[0]["customer_email"], "cust@example.com")

        # Industry A cannot inspect or control Industry B's device
        self.assertEqual(
            self.client.get(
                reverse("industry-devices-detail", args=[dev_b_pk])
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.post(
                reverse("industry-devices-control-power", args=[dev_b_pk]),
                {"command": "off"},
                format="json",
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # Industry A sends OFF command -> command is PENDING, power_status stays UNKNOWN
        cmd_resp = self.client.post(
            reverse("industry-devices-control-power", args=[dev_a_pk]),
            {"command": "off"},
            format="json",
        )
        self.assertEqual(cmd_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(cmd_resp.data["status"], DeviceCommand.Status.PENDING)
        cmd_uuid = cmd_resp.data["command_id"]

        dev_before_ack = self.client.get(
            reverse("industry-devices-detail", args=[dev_a_pk])
        )
        self.assertEqual(dev_before_ack.data["power_status"], "unknown")
        self.assertEqual(dev_before_ack.data["latest_command"]["status"], "pending")

        # ESP32 polls pending commands using X-Device-Key
        self.client.credentials(HTTP_X_DEVICE_KEY=dev_a_key)
        hw_cmds = self.client.get(
            reverse("get-device-commands"),
            {"device_id": "ESP32_IND_A_01"},
        )
        self.assertEqual(hw_cmds.status_code, status.HTTP_200_OK)
        self.assertEqual(len(hw_cmds.data["commands"]), 1)
        self.assertEqual(hw_cmds.data["commands"][0]["command_id"], cmd_uuid)
        self.assertEqual(hw_cmds.data["commands"][0]["target"], "device")
        self.assertIsNone(hw_cmds.data["commands"][0]["channel_id"])
        self.assertEqual(hw_cmds.data["commands"][0]["command"], "off")

        # ESP32 acknowledges execution with confirmed power_status='off'
        ack_resp = self.client.post(
            reverse("acknowledge-device-command"),
            {
                "device_id": "ESP32_IND_A_01",
                "command_id": cmd_uuid,
                "result": "completed",
                "message": "Main relay opened",
                "power_status": "off",
            },
            format="json",
        )
        self.assertEqual(ack_resp.status_code, status.HTTP_200_OK)

        # Industry A now observes confirmed power_status='off' and completed command
        self._login_and_auth("ind_a@example.com", "IndustryPass@123")
        dev_after_ack = self.client.get(
            reverse("industry-devices-detail", args=[dev_a_pk])
        )
        self.assertEqual(dev_after_ack.data["power_status"], "off")
        self.assertEqual(dev_after_ack.data["status"], "online")
        self.assertEqual(dev_after_ack.data["latest_command"]["status"], "completed")

        # Failed ESP32 acknowledgement keeps confirmed power_status='off'
        cmd_on = self.client.post(
            reverse("industry-devices-control-power", args=[dev_a_pk]),
            {"command": "on"},
            format="json",
        )
        self.client.credentials(HTTP_X_DEVICE_KEY=dev_a_key)
        self.client.post(
            reverse("acknowledge-device-command"),
            {
                "device_id": "ESP32_IND_A_01",
                "command_id": cmd_on.data["command_id"],
                "result": "failed",
                "message": "Relay fault",
            },
            format="json",
        )
        self._login_and_auth("ind_a@example.com", "IndustryPass@123")
        dev_after_fail = self.client.get(
            reverse("industry-devices-detail", args=[dev_a_pk])
        )
        self.assertEqual(dev_after_fail.data["power_status"], "off")
        self.assertEqual(dev_after_fail.data["latest_command"]["status"], "failed")
