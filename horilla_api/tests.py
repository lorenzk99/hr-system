"""
horilla_api/tests.py

Integration tests for the Horilla REST API.

Covers:
- /health/          health-check endpoint (no auth required)
- /api/auth/login/  JWT login: valid + invalid credentials
- /api/employee/employees/  list + detail (auth required)
"""

from django.test import TestCase
from rest_framework import status
from rest_framework.test import APITestCase

from employee.models import Employee


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def make_superuser_employee(email="api.admin@example.com", phone="01234567890"):
    """Create an Employee whose auto-created User has superuser privileges."""
    emp = Employee.objects.create(
        employee_first_name="API",
        employee_last_name="Admin",
        email=email,
        phone=phone,
    )
    user = emp.employee_user_id
    user.is_staff = True
    user.is_superuser = True
    user.save()
    return emp, user


# ---------------------------------------------------------------------------
# Health check (no authentication)
# ---------------------------------------------------------------------------

class HealthCheckTest(TestCase):
    def test_health_endpoint_returns_200(self):
        response = self.client.get("/health/")
        self.assertEqual(response.status_code, 200)

    def test_health_endpoint_returns_ok_status(self):
        response = self.client.get("/health/")
        data = response.json()
        self.assertEqual(data.get("status"), "ok")


# ---------------------------------------------------------------------------
# JWT Authentication  /api/auth/login/
# ---------------------------------------------------------------------------

class AuthLoginTest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.emp, cls.user = make_superuser_employee(
            email="login.test@example.com", phone="05551234567"
        )

    def test_valid_credentials_return_200(self):
        response = self.client.post(
            "/api/auth/login/",
            {"username": "login.test@example.com", "password": "05551234567"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_valid_login_returns_access_token(self):
        response = self.client.post(
            "/api/auth/login/",
            {"username": "login.test@example.com", "password": "05551234567"},
            format="json",
        )
        self.assertIn("access", response.data)
        self.assertTrue(len(response.data["access"]) > 0)

    def test_invalid_password_returns_401(self):
        response = self.client.post(
            "/api/auth/login/",
            {"username": "login.test@example.com", "password": "wrongpassword"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_nonexistent_user_returns_401(self):
        response = self.client.post(
            "/api/auth/login/",
            {"username": "nobody@example.com", "password": "irrelevant"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_missing_credentials_returns_401(self):
        response = self.client.post("/api/auth/login/", {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


# ---------------------------------------------------------------------------
# Employee API  /api/employee/employees/
# ---------------------------------------------------------------------------

class EmployeeAPIAuthTest(APITestCase):
    """Verify that all employee endpoints require a valid Bearer token."""

    def test_employee_list_without_token_returns_401(self):
        response = self.client.get("/api/employee/employees/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_employee_detail_without_token_returns_401(self):
        response = self.client.get("/api/employee/employees/1/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class EmployeeAPIAuthenticatedTest(APITestCase):
    """Tests that require a valid JWT token."""

    @classmethod
    def setUpTestData(cls):
        cls.emp, cls.user = make_superuser_employee(
            email="emp.api@example.com", phone="04441234567"
        )

    def _get_token(self):
        response = self.client.post(
            "/api/auth/login/",
            {"username": "emp.api@example.com", "password": "04441234567"},
            format="json",
        )
        return response.data["access"]

    def setUp(self):
        token = self._get_token()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def test_employee_list_returns_200(self):
        response = self.client.get("/api/employee/employees/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_employee_list_returns_paginated_results(self):
        response = self.client.get("/api/employee/employees/")
        # DRF pagination wraps results in 'results' key
        self.assertIn("results", response.data)

    def test_employee_list_contains_created_employee(self):
        response = self.client.get("/api/employee/employees/")
        emails = [e.get("email") for e in response.data.get("results", [])]
        self.assertIn("emp.api@example.com", emails)

    def test_employee_detail_returns_200(self):
        response = self.client.get(f"/api/employee/employees/{self.emp.pk}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_employee_detail_returns_correct_employee(self):
        response = self.client.get(f"/api/employee/employees/{self.emp.pk}/")
        self.assertEqual(response.data.get("email"), "emp.api@example.com")

    def test_token_invalidated_after_logout(self):
        """After removing credentials the next request must be rejected."""
        self.client.credentials()  # clear token
        response = self.client.get("/api/employee/employees/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
