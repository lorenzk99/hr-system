"""
base/tests.py

Tests for the foundational HR models: Company, Department, JobPosition,
WorkType, and EmployeeType. These are the building blocks every other
module depends on.
"""

from django.test import TestCase

from base.models import Company, Department, EmployeeType, JobPosition, WorkType


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_company(name="Acme GmbH"):
    return Company.objects.create(company=name)


def make_department(name="Engineering", company=None):
    dept = Department.objects.create(department=name)
    if company:
        dept.company_id.add(company)
    return dept


# ---------------------------------------------------------------------------
# Company
# ---------------------------------------------------------------------------

class CompanyModelTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.company = make_company("Acme GmbH")

    def test_string_representation(self):
        self.assertIn("Acme", str(self.company))

    def test_hq_defaults_to_false(self):
        self.assertFalse(self.company.hq)

    def test_is_active_defaults_to_true(self):
        self.assertTrue(self.company.is_active)

    def test_created_at_is_set_on_creation(self):
        self.assertIsNotNone(self.company.created_at)

    def test_multiple_companies_have_unique_pks(self):
        c2 = make_company("Beta Corp")
        self.assertNotEqual(self.company.pk, c2.pk)

    def test_hq_flag_can_be_toggled(self):
        hq = make_company("HQ Corp")
        hq.hq = True
        hq.save()
        hq.refresh_from_db()
        self.assertTrue(hq.hq)

    def test_company_can_be_deactivated(self):
        c = make_company("Inactive Corp")
        c.is_active = False
        c.save()
        c.refresh_from_db()
        self.assertFalse(c.is_active)


# ---------------------------------------------------------------------------
# Department
# ---------------------------------------------------------------------------

class DepartmentModelTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.company = make_company()
        cls.dept = make_department("Engineering", cls.company)

    def test_string_representation(self):
        self.assertIn("Engineering", str(self.dept))

    def test_company_linked_via_m2m(self):
        self.assertIn(self.company, self.dept.company_id.all())

    def test_is_active_defaults_to_true(self):
        self.assertTrue(self.dept.is_active)

    def test_multiple_departments_per_company(self):
        hr = make_department("HR", self.company)
        finance = make_department("Finance", self.company)
        company_depts = Department.objects.filter(company_id=self.company)
        self.assertIn(hr, company_depts)
        self.assertIn(finance, company_depts)

    def test_department_without_company_is_allowed(self):
        dept = Department.objects.create(department="Standalone")
        self.assertEqual(dept.company_id.count(), 0)


# ---------------------------------------------------------------------------
# JobPosition
# ---------------------------------------------------------------------------

class JobPositionModelTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.company = make_company()
        cls.dept = make_department("Engineering", cls.company)
        cls.position = JobPosition.objects.create(
            job_position="Backend Developer",
            department_id=cls.dept,
        )

    def test_string_representation(self):
        self.assertIn("Backend Developer", str(self.position))

    def test_department_foreign_key(self):
        self.assertEqual(self.position.department_id, self.dept)

    def test_multiple_positions_per_department(self):
        JobPosition.objects.create(
            job_position="Frontend Developer",
            department_id=self.dept,
        )
        count = JobPosition.objects.filter(department_id=self.dept).count()
        self.assertEqual(count, 2)

    def test_is_active_defaults_to_true(self):
        self.assertTrue(self.position.is_active)


# ---------------------------------------------------------------------------
# WorkType & EmployeeType
# ---------------------------------------------------------------------------

class WorkTypeTest(TestCase):
    def test_create_work_type(self):
        wt = WorkType.objects.create(work_type="Remote")
        self.assertEqual(wt.work_type, "Remote")

    def test_work_type_is_active_by_default(self):
        wt = WorkType.objects.create(work_type="On-Site")
        self.assertTrue(wt.is_active)

    def test_multiple_work_types_coexist(self):
        WorkType.objects.create(work_type="Hybrid")
        WorkType.objects.create(work_type="Flexible")
        self.assertGreaterEqual(WorkType.objects.count(), 2)


class EmployeeTypeTest(TestCase):
    def test_create_employee_type(self):
        et = EmployeeType.objects.create(employee_type="Full-time")
        self.assertEqual(et.employee_type, "Full-time")

    def test_employee_type_is_active_by_default(self):
        et = EmployeeType.objects.create(employee_type="Part-time")
        self.assertTrue(et.is_active)

    def test_multiple_employee_types_coexist(self):
        EmployeeType.objects.create(employee_type="Contractor")
        EmployeeType.objects.create(employee_type="Intern")
        self.assertGreaterEqual(EmployeeType.objects.count(), 2)
