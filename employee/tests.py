"""
employee/tests.py

Tests for the Employee model and its automatically created related objects.

Key behaviours under test:
- Employee.save() auto-creates a Django User (username=email, password=phone)
- Employee.save() auto-creates EmployeeWorkInformation
- BonusPoint is auto-created via post_save signal
- email must be unique across employees
- Work information can be updated independently
"""

from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase

from base.models import Company, Department, EmployeeType, JobPosition, WorkType
from employee.models import BonusPoint, Employee, EmployeeWorkInformation

User = get_user_model()

# ---------------------------------------------------------------------------
# Shared helper
# ---------------------------------------------------------------------------

_seq = 0


def make_employee(first_name="Jane", last_name="Doe", email=None, phone="01234567890"):
    global _seq
    _seq += 1
    return Employee.objects.create(
        employee_first_name=first_name,
        employee_last_name=last_name,
        email=email or f"emp{_seq}@example.com",
        phone=phone,
    )


# ---------------------------------------------------------------------------
# Creation & automatic side-effects
# ---------------------------------------------------------------------------

class EmployeeCreationTest(TestCase):
    def test_required_fields_are_persisted(self):
        emp = make_employee(first_name="Anna", last_name="Schmidt", email="anna@example.com")
        self.assertEqual(emp.employee_first_name, "Anna")
        self.assertEqual(emp.employee_last_name, "Schmidt")
        self.assertEqual(emp.email, "anna@example.com")

    def test_django_user_is_auto_created(self):
        emp = make_employee(email="autouser@example.com", phone="09876543210")
        self.assertIsNotNone(emp.employee_user_id)
        user = User.objects.filter(username="autouser@example.com").first()
        self.assertIsNotNone(user)
        self.assertEqual(emp.employee_user_id, user)

    def test_user_password_equals_phone(self):
        emp = make_employee(email="pwdtest@example.com", phone="05551234567")
        self.assertTrue(emp.employee_user_id.check_password("05551234567"))

    def test_work_information_is_auto_created(self):
        emp = make_employee(email="workinfo@example.com")
        self.assertTrue(EmployeeWorkInformation.objects.filter(employee_id=emp).exists())

    def test_bonus_point_is_auto_created_via_signal(self):
        emp = make_employee(email="bonus@example.com")
        self.assertTrue(BonusPoint.objects.filter(employee_id=emp).exists())

    def test_bonus_point_starts_at_zero(self):
        emp = make_employee(email="bonuszero@example.com")
        bp = BonusPoint.objects.get(employee_id=emp)
        self.assertEqual(bp.points, 0)

    def test_is_active_defaults_to_true(self):
        emp = make_employee(email="active@example.com")
        self.assertTrue(emp.is_active)

    def test_gender_defaults_to_male(self):
        emp = make_employee(email="gender@example.com")
        self.assertEqual(emp.gender, "male")

    def test_marital_status_defaults_to_single(self):
        emp = make_employee(email="marital@example.com")
        self.assertEqual(emp.marital_status, "single")

    def test_string_representation_contains_first_name(self):
        emp = make_employee(first_name="Max", last_name="Mustermann", email="max@example.com")
        self.assertIn("Max", str(emp))


# ---------------------------------------------------------------------------
# Uniqueness constraints
# ---------------------------------------------------------------------------

class EmployeeUniquenessTest(TestCase):
    def test_duplicate_email_raises_exception(self):
        make_employee(email="dup@example.com")
        with self.assertRaises(Exception):
            make_employee(first_name="Other", email="dup@example.com")

    def test_distinct_emails_are_accepted(self):
        emp1 = make_employee(email="first@example.com")
        emp2 = make_employee(email="second@example.com")
        self.assertNotEqual(emp1.pk, emp2.pk)


# ---------------------------------------------------------------------------
# Work information
# ---------------------------------------------------------------------------

class EmployeeWorkInformationTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.company = Company.objects.create(company="Acme GmbH")
        cls.dept = Department.objects.create(department="Engineering")
        cls.dept.company_id.add(cls.company)
        cls.position = JobPosition.objects.create(
            job_position="Developer", department_id=cls.dept
        )
        cls.work_type = WorkType.objects.create(work_type="Remote")
        cls.emp_type = EmployeeType.objects.create(employee_type="Full-time")

    def setUp(self):
        self.emp = make_employee()

    def test_work_info_record_exists_after_create(self):
        self.assertTrue(
            EmployeeWorkInformation.objects.filter(employee_id=self.emp).exists()
        )

    def test_assign_company(self):
        info = EmployeeWorkInformation.objects.get(employee_id=self.emp)
        info.company_id = self.company
        info.save()
        info.refresh_from_db()
        self.assertEqual(info.company_id, self.company)

    def test_assign_department(self):
        info = EmployeeWorkInformation.objects.get(employee_id=self.emp)
        info.department_id = self.dept
        info.save()
        info.refresh_from_db()
        self.assertEqual(info.department_id, self.dept)

    def test_assign_job_position(self):
        info = EmployeeWorkInformation.objects.get(employee_id=self.emp)
        info.job_position_id = self.position
        info.save()
        info.refresh_from_db()
        self.assertEqual(info.job_position_id, self.position)

    def test_set_joining_date(self):
        info = EmployeeWorkInformation.objects.get(employee_id=self.emp)
        info.date_joining = date(2024, 1, 15)
        info.save()
        info.refresh_from_db()
        self.assertEqual(info.date_joining, date(2024, 1, 15))

    def test_set_basic_salary(self):
        info = EmployeeWorkInformation.objects.get(employee_id=self.emp)
        info.basic_salary = 50000
        info.save()
        info.refresh_from_db()
        self.assertEqual(info.basic_salary, 50000)

    def test_reporting_manager_can_be_assigned(self):
        manager = make_employee()
        info = EmployeeWorkInformation.objects.get(employee_id=self.emp)
        info.reporting_manager_id = manager
        info.save()
        info.refresh_from_db()
        self.assertEqual(info.reporting_manager_id, manager)


# ---------------------------------------------------------------------------
# Employee status transitions
# ---------------------------------------------------------------------------

class EmployeeStatusTest(TestCase):
    def test_employee_can_be_deactivated(self):
        emp = make_employee()
        emp.is_active = False
        emp.save()
        emp.refresh_from_db()
        self.assertFalse(emp.is_active)

    def test_employee_can_be_reactivated(self):
        emp = make_employee()
        emp.is_active = False
        emp.save()
        emp.is_active = True
        emp.save()
        emp.refresh_from_db()
        self.assertTrue(emp.is_active)
