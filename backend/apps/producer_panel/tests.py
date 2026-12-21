from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import Customer, Industry

User = get_user_model()


class ProducerPanelTests(APITestCase):
    def setUp(self):
        self.ind_user_a = User.objects.create_user(
            username="ind_a@example.com",
            email="ind_a@example.com",
            password="IndustryPass@123",
            first_name="Solar Corp A",
        )
        self.industry_a = Industry.objects.create(
            user=self.ind_user_a,
            industry_id="IND_A_001",
        )

        self.ind_user_b = User.objects.create_user(
            username="ind_b@example.com",
            email="ind_b@example.com",
            password="IndustryPass@123",
            first_name="Solar Corp B",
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

    def test_producer_permissions_crud_validation_and_isolation(self):
        # Unauthenticated request returns 401
        self.assertEqual(
            self.client.get(reverse("producers-list")).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        # Customer user cannot access Producer APIs (403)
        cust_login = self._login_and_auth("cust@example.com", "CustomerPass@123")
        self.assertEqual(cust_login.data["role"], "customer")
        self.assertEqual(
            self.client.get(reverse("producers-list")).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # 1. Industry A login works
        ind_login = self._login_and_auth("ind_a@example.com", "IndustryPass@123")
        self.assertEqual(ind_login.data["role"], "industry")

        # 2. Producer creation works & assigns industry automatically
        prod_resp = self.client.post(
            reverse("producers-list"),
            {"name": "Solar Corp A Plant"},
            format="json",
        )
        self.assertEqual(prod_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(prod_resp.data["industry"], self.industry_a.id)
        producer_a_id = prod_resp.data["id"]

        # Duplicate producer for same industry is rejected cleanly
        dup_prod = self.client.post(
            reverse("producers-list"),
            {"name": "Duplicate"},
            format="json",
        )
        self.assertEqual(dup_prod.status_code, status.HTTP_400_BAD_REQUEST)

        # 3. Solar panel creation & validation
        bad_panel = self.client.post(
            reverse("solar-panels-list"),
            {"name": "Invalid Panel", "capacity": -5.0, "is_active": True},
            format="json",
        )
        self.assertEqual(bad_panel.status_code, status.HTTP_400_BAD_REQUEST)

        panel_resp = self.client.post(
            reverse("solar-panels-list"),
            {"name": "Roof Array 1", "capacity": 50.0, "is_active": True},
            format="json",
        )
        self.assertEqual(panel_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(panel_resp.data["producer"], producer_a_id)
        panel_a_id = panel_resp.data["id"]

        # 4. Solar readings saved & invalid readings rejected
        bad_solar_read = self.client.post(
            reverse("solar-readings-list"),
            {
                "solar_panel": panel_a_id,
                "voltage": -10,
                "current": 12.0,
                "power": 4.8,
                "energy": 10.5,
            },
            format="json",
        )
        self.assertEqual(bad_solar_read.status_code, status.HTTP_400_BAD_REQUEST)

        solar_read = self.client.post(
            reverse("solar-readings-list"),
            {
                "solar_panel": panel_a_id,
                "voltage": 400.0,
                "current": 12.0,
                "power": 4.8,
                "energy": 18.5,
            },
            format="json",
        )
        self.assertEqual(solar_read.status_code, status.HTTP_201_CREATED)

        # 5. Battery creation
        bat_resp = self.client.post(
            reverse("batteries-list"),
            {"name": "Main LFP Bank", "capacity": 100.0, "is_active": True},
            format="json",
        )
        self.assertEqual(bat_resp.status_code, status.HTTP_201_CREATED)
        battery_a_id = bat_resp.data["id"]

        # 6. Battery reading validation (0..100%) and save
        bad_bat_read = self.client.post(
            reverse("battery-readings-list"),
            {
                "battery": battery_a_id,
                "voltage": 48.0,
                "current": 20.0,
                "power": 0.96,
                "battery_percentage": 120.0,
                "stored_energy": 80.0,
                "status": "charging",
            },
            format="json",
        )
        self.assertEqual(bad_bat_read.status_code, status.HTTP_400_BAD_REQUEST)

        bat_read = self.client.post(
            reverse("battery-readings-list"),
            {
                "battery": battery_a_id,
                "voltage": 48.5,
                "current": 20.0,
                "power": 0.97,
                "battery_percentage": 82.5,
                "stored_energy": 82.5,
                "status": "charging",
            },
            format="json",
        )
        self.assertEqual(bat_read.status_code, status.HTTP_201_CREATED)

        # 7. Consumer demand & Power distribution
        demand_resp = self.client.post(
            reverse("consumer-demand-list"),
            {"total_demand": 35.5},
            format="json",
        )
        self.assertEqual(demand_resp.status_code, status.HTTP_201_CREATED)

        dist_resp = self.client.post(
            reverse("power-distribution-list"),
            {
                "available_power": 50.0,
                "supplied_power": 35.5,
                "supply_status": "normal",
            },
            format="json",
        )
        self.assertEqual(dist_resp.status_code, status.HTTP_201_CREATED)

        # 8. Producer alerts created and retrieved
        alert_resp = self.client.post(
            reverse("producer-alerts-list"),
            {
                "message": "Battery charge below 20%",
                "alert_type": "low_battery",
                "is_resolved": False,
            },
            format="json",
        )
        self.assertEqual(alert_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            len(self.client.get(reverse("producer-alerts-list")).data),
            1,
        )

        # 9. Industry B ownership isolation
        self._login_and_auth("ind_b@example.com", "IndustryPass@123")
        prod_b = self.client.post(
            reverse("producers-list"),
            {"name": "Solar Corp B Plant"},
            format="json",
        )
        self.assertEqual(prod_b.status_code, status.HTTP_201_CREATED)

        self.assertEqual(self.client.get(reverse("solar-panels-list")).data, [])
        self.assertEqual(self.client.get(reverse("solar-readings-list")).data, [])
        self.assertEqual(self.client.get(reverse("batteries-list")).data, [])
        self.assertEqual(self.client.get(reverse("battery-readings-list")).data, [])
        self.assertEqual(self.client.get(reverse("consumer-demand-list")).data, [])
        self.assertEqual(self.client.get(reverse("power-distribution-list")).data, [])
        self.assertEqual(self.client.get(reverse("producer-alerts-list")).data, [])

        # Cannot access Industry A's solar panel detail
        self.assertEqual(
            self.client.get(reverse("solar-panels-detail", args=[panel_a_id])).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # Cannot attach reading to Industry A's solar panel or battery (403 PermissionDenied)
        hijack_solar = self.client.post(
            reverse("solar-readings-list"),
            {
                "solar_panel": panel_a_id,
                "voltage": 400.0,
                "current": 10.0,
                "power": 4.0,
                "energy": 5.0,
            },
            format="json",
        )
        self.assertEqual(hijack_solar.status_code, status.HTTP_403_FORBIDDEN)

        hijack_battery = self.client.post(
            reverse("battery-readings-list"),
            {
                "battery": battery_a_id,
                "voltage": 48.0,
                "current": 10.0,
                "power": 0.48,
                "battery_percentage": 50.0,
                "stored_energy": 50.0,
                "status": "idle",
            },
            format="json",
        )
        self.assertEqual(hijack_battery.status_code, status.HTTP_403_FORBIDDEN)

        # Cannot reassign reading to Industry A's panel on PATCH update
        panel_b = self.client.post(
            reverse("solar-panels-list"),
            {"name": "Panel B", "capacity": 20.0, "is_active": True},
            format="json",
        )
        read_b = self.client.post(
            reverse("solar-readings-list"),
            {
                "solar_panel": panel_b.data["id"],
                "voltage": 350.0,
                "current": 8.0,
                "power": 2.8,
                "energy": 4.0,
            },
            format="json",
        )
        self.assertEqual(read_b.status_code, status.HTTP_201_CREATED)
        patch_hijack = self.client.patch(
            reverse("solar-readings-detail", args=[read_b.data["id"]]),
            {"solar_panel": panel_a_id},
            format="json",
        )
        self.assertEqual(patch_hijack.status_code, status.HTTP_403_FORBIDDEN)
