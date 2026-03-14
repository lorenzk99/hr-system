"""
attendance/tests.py

Tests for the Attendance module.

Covers:
- Creating attendance records (clock-in / clock-out)
- Unique constraint: one record per employee per date
- AttendanceOverTime tracking
- Field defaults
"""

import datetime

from django.test import TestCase

from attendance.models import Attendance, AttendanceOverTime
from base.models import EmployeeShiftDay
from employee.models import Employee

# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

_seq = 0


def _ensure_shift_days():
    """Create the 7 EmployeeShiftDay seed records if they don't exist.

    In tests the AppConfig.ready() seed runs against a different DB state;
    the records must be (re-)created inside each test's transaction.
    """
    days = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    for day in days:
        EmployeeShiftDay.objects.get_or_create(day=day)


def make_employee(email=None, phone="01234567890"):
    global _seq
    _seq += 1
    return Employee.objects.create(
        employee_first_name="Attend",
        employee_last_name="Tester",
        email=email or f"att{_seq}@example.com",
        phone=phone,
    )


def make_attendance(emp, date, clock_in=None, clock_out=None, worked_hour="00:00"):
    kwargs = dict(
        employee_id=emp,
        attendance_date=date,
        attendance_clock_in_date=date,
        attendance_worked_hour=worked_hour,
    )
    if clock_in:
        kwargs["attendance_clock_in"] = clock_in
    if clock_out:
        kwargs["attendance_clock_out"] = clock_out
        kwargs["attendance_clock_out_date"] = date
    return Attendance.objects.create(**kwargs)


# ---------------------------------------------------------------------------
# Attendance record creation
# ---------------------------------------------------------------------------

class AttendanceCreationTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        _ensure_shift_days()
        cls.emp = make_employee(email="att_create@example.com")
        cls.date = datetime.date(2025, 6, 15)

    def test_attendance_record_is_created(self):
        att = make_attendance(self.emp, self.date)
        self.assertEqual(att.employee_id, self.emp)
        self.assertEqual(att.attendance_date, self.date)

    def test_clock_in_is_stored(self):
        att = make_attendance(self.emp, self.date, clock_in=datetime.time(9, 0))
        self.assertEqual(att.attendance_clock_in, datetime.time(9, 0))

    def test_clock_out_is_stored(self):
        att = make_attendance(
            self.emp, self.date,
            clock_in=datetime.time(9, 0),
            clock_out=datetime.time(18, 0),
            worked_hour="09:00",
        )
        self.assertEqual(att.attendance_clock_out, datetime.time(18, 0))
        self.assertEqual(att.attendance_worked_hour, "09:00")

    def test_attendance_not_validated_by_default(self):
        att = make_attendance(self.emp, self.date)
        self.assertFalse(att.attendance_validated)

    def test_overtime_approve_defaults_to_false(self):
        att = make_attendance(self.emp, self.date)
        self.assertFalse(att.attendance_overtime_approve)

    def test_worked_hour_defaults_to_zero(self):
        att = make_attendance(self.emp, self.date)
        self.assertEqual(att.attendance_worked_hour, "00:00")

    def test_string_representation(self):
        att = make_attendance(self.emp, self.date)
        self.assertIsNotNone(str(att))


# ---------------------------------------------------------------------------
# Unique constraint
# ---------------------------------------------------------------------------

class AttendanceUniqueConstraintTest(TestCase):
    def setUp(self):
        _ensure_shift_days()

    def test_duplicate_employee_date_raises_exception(self):
        emp = make_employee(email="dup_att@example.com")
        date = datetime.date(2025, 6, 20)
        make_attendance(emp, date)
        with self.assertRaises(Exception):
            make_attendance(emp, date)

    def test_same_employee_different_dates_allowed(self):
        emp = make_employee(email="multidate@example.com")
        make_attendance(emp, datetime.date(2025, 6, 1))
        make_attendance(emp, datetime.date(2025, 6, 2))
        count = Attendance.objects.filter(employee_id=emp).count()
        self.assertEqual(count, 2)

    def test_same_date_different_employees_allowed(self):
        emp1 = make_employee(email="emp1_att@example.com")
        emp2 = make_employee(email="emp2_att@example.com")
        date = datetime.date(2025, 6, 5)
        make_attendance(emp1, date)
        make_attendance(emp2, date)
        self.assertEqual(Attendance.objects.filter(attendance_date=date).count(), 2)


# ---------------------------------------------------------------------------
# AttendanceOverTime
# ---------------------------------------------------------------------------

class AttendanceOverTimeTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        _ensure_shift_days()
        cls.emp = make_employee(email="ot@example.com")

    def test_create_overtime_record(self):
        ot = AttendanceOverTime.objects.create(
            employee_id=self.emp,
            month="June",
            year="2025",
            overtime="02:30",
        )
        self.assertEqual(ot.overtime, "02:30")

    def test_worked_hours_default_is_zero(self):
        ot = AttendanceOverTime.objects.create(
            employee_id=self.emp,
            month="July",
            year="2025",
        )
        self.assertEqual(ot.worked_hours, "00:00")

    def test_unique_employee_month_year(self):
        AttendanceOverTime.objects.create(
            employee_id=self.emp, month="August", year="2025"
        )
        with self.assertRaises(Exception):
            AttendanceOverTime.objects.create(
                employee_id=self.emp, month="August", year="2025"
            )

    def test_overtime_can_be_updated(self):
        ot = AttendanceOverTime.objects.create(
            employee_id=self.emp,
            month="September",
            year="2025",
            overtime="01:00",
        )
        ot.overtime = "03:00"
        ot.save()
        ot.refresh_from_db()
        self.assertEqual(ot.overtime, "03:00")
