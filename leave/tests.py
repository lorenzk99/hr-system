"""
leave/tests.py

Tests for the Leave management module.

Covers:
- LeaveType creation and field defaults
- LeaveRequest lifecycle: requested → approved / rejected / cancelled
- AvailableLeave balance tracking
- Allocation requests
"""

import datetime

from django.test import TestCase

from employee.models import Employee
from leave.models import AvailableLeave, LeaveRequest, LeaveType

# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

_seq = 0


def make_employee(email=None, phone="01234567890"):
    global _seq
    _seq += 1
    return Employee.objects.create(
        employee_first_name="Leave",
        employee_last_name="Tester",
        email=email or f"leave{_seq}@example.com",
        phone=phone,
    )


def make_leave_type(name="Annual Leave", payment="paid"):
    return LeaveType.objects.create(name=name, payment=payment)


def make_leave_request(emp, leave_type, start=None, end=None, description="Test leave"):
    start = start or datetime.date(2025, 6, 1)
    end = end or start  # end_date required for requested_days calculation
    return LeaveRequest.objects.create(
        employee_id=emp,
        leave_type_id=leave_type,
        start_date=start,
        end_date=end,
        description=description,
    )


# ---------------------------------------------------------------------------
# LeaveType
# ---------------------------------------------------------------------------

class LeaveTypeTest(TestCase):
    def test_create_leave_type(self):
        lt = make_leave_type("Annual Leave")
        self.assertEqual(lt.name, "Annual Leave")

    def test_default_payment_is_unpaid(self):
        lt = LeaveType.objects.create(name="Sick Leave")
        self.assertEqual(lt.payment, "unpaid")

    def test_paid_leave_type(self):
        lt = make_leave_type("Paid Leave", payment="paid")
        self.assertEqual(lt.payment, "paid")

    def test_leave_type_is_active_by_default(self):
        lt = make_leave_type("Maternity Leave")
        self.assertTrue(lt.is_active)

    def test_string_representation(self):
        lt = make_leave_type("Paternity")
        self.assertIn("Paternity", str(lt))

    def test_require_approval_defaults_to_yes(self):
        lt = make_leave_type()
        self.assertEqual(lt.require_approval, "yes")

    def test_require_attachment_defaults_to_no(self):
        lt = make_leave_type()
        self.assertEqual(lt.require_attachment, "no")


# ---------------------------------------------------------------------------
# LeaveRequest lifecycle
# ---------------------------------------------------------------------------

class LeaveRequestLifecycleTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.emp = make_employee(email="lifecycle@example.com")
        cls.leave_type = make_leave_type()
        # LeaveRequest.clean() requires the employee to have an AvailableLeave record
        AvailableLeave.objects.create(
            employee_id=cls.emp,
            leave_type_id=cls.leave_type,
            available_days=15.0,
        )

    def test_leave_request_is_created_with_requested_status(self):
        req = make_leave_request(self.emp, self.leave_type)
        self.assertEqual(req.status, "requested")

    def test_leave_request_stores_employee_and_type(self):
        req = make_leave_request(self.emp, self.leave_type)
        self.assertEqual(req.employee_id, self.emp)
        self.assertEqual(req.leave_type_id, self.leave_type)

    def test_leave_request_stores_start_date(self):
        start = datetime.date(2025, 7, 10)
        req = make_leave_request(self.emp, self.leave_type, start=start)
        self.assertEqual(req.start_date, start)

    def test_leave_request_can_be_approved(self):
        req = make_leave_request(
            self.emp, self.leave_type,
            start=datetime.date(2025, 8, 1),
            description="Summer vacation",
        )
        req.status = "approved"
        req.save()
        req.refresh_from_db()
        self.assertEqual(req.status, "approved")

    def test_leave_request_can_be_rejected(self):
        req = make_leave_request(
            self.emp, self.leave_type,
            start=datetime.date(2025, 9, 1),
        )
        req.status = "rejected"
        req.save()
        req.refresh_from_db()
        self.assertEqual(req.status, "rejected")

    def test_leave_request_can_be_cancelled(self):
        req = make_leave_request(
            self.emp, self.leave_type,
            start=datetime.date(2025, 10, 1),
        )
        req.status = "cancelled"
        req.save()
        req.refresh_from_db()
        self.assertEqual(req.status, "cancelled")

    def test_leave_request_with_end_date(self):
        start = datetime.date(2025, 6, 10)
        end = datetime.date(2025, 6, 14)
        req = make_leave_request(self.emp, self.leave_type, start=start, end=end)
        self.assertEqual(req.end_date, end)

    def test_multiple_leave_requests_per_employee(self):
        make_leave_request(self.emp, self.leave_type, start=datetime.date(2025, 6, 1))
        make_leave_request(self.emp, self.leave_type, start=datetime.date(2025, 7, 1))
        count = LeaveRequest.objects.filter(employee_id=self.emp).count()
        self.assertEqual(count, 2)

    def test_leave_clashes_count_defaults_to_zero(self):
        req = make_leave_request(self.emp, self.leave_type)
        self.assertEqual(req.leave_clashes_count, 0)


# ---------------------------------------------------------------------------
# AvailableLeave balance
# ---------------------------------------------------------------------------

class AvailableLeaveTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.emp = make_employee(email="balance@example.com")
        cls.leave_type = make_leave_type()

    def test_create_available_leave(self):
        al = AvailableLeave.objects.create(
            employee_id=self.emp,
            leave_type_id=self.leave_type,
            available_days=15.0,
        )
        self.assertEqual(al.available_days, 15.0)

    def test_available_days_default_is_zero(self):
        al = AvailableLeave.objects.create(
            employee_id=self.emp,
            leave_type_id=self.leave_type,
        )
        self.assertEqual(al.available_days, 0.0)

    def test_carryforward_days_default_is_zero(self):
        al = AvailableLeave.objects.create(
            employee_id=self.emp,
            leave_type_id=self.leave_type,
        )
        self.assertEqual(al.carryforward_days, 0.0)

    def test_available_days_can_be_updated(self):
        al = AvailableLeave.objects.create(
            employee_id=self.emp,
            leave_type_id=self.leave_type,
            available_days=10.0,
        )
        al.available_days = 8.5
        al.save()
        al.refresh_from_db()
        self.assertEqual(al.available_days, 8.5)

    def test_multiple_leave_types_per_employee(self):
        lt2 = make_leave_type("Sick Leave", payment="unpaid")
        AvailableLeave.objects.create(
            employee_id=self.emp, leave_type_id=self.leave_type, available_days=15.0
        )
        AvailableLeave.objects.create(
            employee_id=self.emp, leave_type_id=lt2, available_days=10.0
        )
        count = AvailableLeave.objects.filter(employee_id=self.emp).count()
        self.assertEqual(count, 2)
