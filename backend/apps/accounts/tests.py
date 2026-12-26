from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Customer, Industry

User = get_user_model()


class AccountsAPITests(APITestCase):
    def test_customer_registration_and_login(self):
        register_url = reverse('register')
        login_url = reverse('login')

        resp = self.client.post(
            register_url,
            {
                'name': 'Ravi',
                'email': 'Ravi@Example.com',
                'password': 'StrongPassword@123',
                'role': 'customer',
                'age': 25,
            },
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data['message'], 'Registration successful')
        self.assertTrue(Customer.objects.filter(user__email='ravi@example.com').exists())

        login_resp = self.client.post(
            login_url,
            {
                'email': 'ravi@example.com',
                'password': 'StrongPassword@123',
            },
            format='json',
        )
        self.assertEqual(login_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(login_resp.data['role'], 'customer')
        self.assertEqual(login_resp.data['user']['name'], 'Ravi')
        self.assertIn('access', login_resp.data['tokens'])
        self.assertIn('refresh', login_resp.data['tokens'])

        # Verify returned JWT works on a protected customer endpoint
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {login_resp.data['tokens']['access']}"
        )
        devices_resp = self.client.get(reverse('devices-list'))
        self.assertEqual(devices_resp.status_code, status.HTTP_200_OK)

    def test_industry_registration_and_login(self):
        resp = self.client.post(
            reverse('register'),
            {
                'name': 'ABC Industries',
                'email': 'abc@example.com',
                'password': 'StrongPassword@123',
                'role': 'industry',
                'industry_id': 'IND001',
            },
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(Industry.objects.filter(industry_id='IND001').exists())

        login_resp = self.client.post(
            reverse('login'),
            {
                'email': 'abc@example.com',
                'password': 'StrongPassword@123',
            },
            format='json',
        )
        self.assertEqual(login_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(login_resp.data['role'], 'industry')

        # Verify returned JWT works on a protected industry endpoint
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {login_resp.data['tokens']['access']}"
        )
        devices_resp = self.client.get(reverse('industry-devices-list'))
        self.assertEqual(devices_resp.status_code, status.HTTP_200_OK)

        # Single-Industry enforcement: registering a second Industry must fail (400)
        self.client.credentials()
        second_ind = self.client.post(
            reverse('register'),
            {
                'name': 'Second Industry',
                'email': 'second_ind@example.com',
                'password': 'StrongPassword@123',
                'role': 'industry',
                'industry_id': 'IND002',
            },
            format='json',
        )
        self.assertEqual(second_ind.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Industry.objects.count(), 1)

        # New customer automatically links to the central Industry
        cust_resp = self.client.post(
            reverse('register'),
            {
                'name': 'Linked Customer',
                'email': 'linked@example.com',
                'password': 'StrongPassword@123',
                'role': 'customer',
                'age': 26,
            },
            format='json',
        )
        self.assertEqual(cust_resp.status_code, status.HTTP_201_CREATED)
        linked_cust = Customer.objects.get(user__email='linked@example.com')
        self.assertEqual(linked_cust.industry.industry_id, 'IND001')

    def test_missing_role_fields_do_not_create_orphan_user(self):
        resp_missing_age = self.client.post(
            reverse('register'),
            {
                'name': 'No Age',
                'email': 'noage@example.com',
                'password': 'StrongPassword@123',
                'role': 'customer',
            },
            format='json',
        )
        self.assertEqual(resp_missing_age.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', resp_missing_age.data)
        self.assertFalse(User.objects.filter(email='noage@example.com').exists())

        resp_missing_ind = self.client.post(
            reverse('register'),
            {
                'name': 'No Ind',
                'email': 'noind@example.com',
                'password': 'StrongPassword@123',
                'role': 'industry',
            },
            format='json',
        )
        self.assertEqual(resp_missing_ind.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(email='noind@example.com').exists())

    def test_duplicate_email_weak_password_and_invalid_login(self):
        self.client.post(
            reverse('register'),
            {
                'name': 'Ravi',
                'email': 'dup@example.com',
                'password': 'StrongPassword@123',
                'role': 'customer',
                'age': 25,
            },
            format='json',
        )

        dup_resp = self.client.post(
            reverse('register'),
            {
                'name': 'Ravi 2',
                'email': 'DUP@example.com',
                'password': 'StrongPassword@123',
                'role': 'customer',
                'age': 30,
            },
            format='json',
        )
        self.assertEqual(dup_resp.status_code, status.HTTP_400_BAD_REQUEST)

        weak_resp = self.client.post(
            reverse('register'),
            {
                'name': 'Weak',
                'email': 'weak@example.com',
                'password': '123',
                'role': 'customer',
                'age': 22,
            },
            format='json',
        )
        self.assertEqual(weak_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIsInstance(weak_resp.data['error'], list)

        bad_login = self.client.post(
            reverse('login'),
            {
                'email': 'dup@example.com',
                'password': 'WrongPassword@123',
            },
            format='json',
        )
        self.assertEqual(bad_login.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_unauthorized_and_cross_role_access(self):
        # Missing token -> 401 Unauthorized
        self.client.credentials()
        self.assertEqual(
            self.client.get(reverse('devices-list')).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.client.get(reverse('industry-devices-list')).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        # Invalid token -> 401 Unauthorized
        self.client.credentials(HTTP_AUTHORIZATION='Bearer invalid.token.value')
        self.assertEqual(
            self.client.get(reverse('devices-list')).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        # Customer token cannot access Industry endpoint -> 403 Forbidden
        self.client.credentials()
        self.client.post(
            reverse('register'),
            {
                'name': 'Cust Only',
                'email': 'custonly@example.com',
                'password': 'StrongPassword@123',
                'role': 'customer',
                'age': 24,
            },
            format='json',
        )
        login_resp = self.client.post(
            reverse('login'),
            {
                'email': 'custonly@example.com',
                'password': 'StrongPassword@123',
            },
            format='json',
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {login_resp.data['tokens']['access']}"
        )
        self.assertEqual(
            self.client.get(reverse('industry-devices-list')).status_code,
            status.HTTP_403_FORBIDDEN,
        )
