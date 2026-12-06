from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Employee, Shift, ShiftAssignment, ShiftTemplate, Team
from .services import generate_shifts, quarter_progress
from .views import current_week_bounds


class HomeViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.team = Team.objects.create(name="Alpha")
        cls.other_team = Team.objects.create(name="Beta")
        cls.manager = User.objects.create_user("manager", password="pw")
        cls.manager.groups.add(Group.objects.get(name="Shift Manager"))
        Employee.objects.create(user=cls.manager, team=cls.team)
        cls.mate = Employee.objects.create(
            user=User.objects.create_user("mate", first_name="Mia", password="pw"),
            team=cls.team,
        )
        cls.stranger = Employee.objects.create(
            user=User.objects.create_user("stranger", first_name="Sam", password="pw"),
            team=cls.other_team,
        )
        week_start, _ = current_week_bounds()
        cls.this_week = Shift.objects.create(
            title="This week",
            start=week_start + timedelta(hours=9),
            end=week_start + timedelta(hours=17),
        )
        cls.next_week = Shift.objects.create(
            title="Next week",
            start=week_start + timedelta(days=8),
            end=week_start + timedelta(days=8, hours=8),
        )
        cls.other = Shift.objects.create(
            title="Other team",
            start=week_start + timedelta(hours=9),
            end=week_start + timedelta(hours=17),
        )
        ShiftAssignment.objects.create(shift=cls.this_week, employee=cls.mate)
        ShiftAssignment.objects.create(shift=cls.next_week, employee=cls.mate)
        ShiftAssignment.objects.create(shift=cls.other, employee=cls.stranger)

    def test_requires_login(self):
        response = self.client.get(reverse("shifts:home"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("login", response.url)

    def test_non_manager_sees_employee_home(self):
        self.client.login(username="mate", password="pw")
        response = self.client.get(reverse("shifts:home"))
        self.assertTemplateUsed(response, "shifts/employee_home.html")

    def test_manager_sees_team_and_week_schedule(self):
        self.client.login(username="manager", password="pw")
        response = self.client.get(reverse("shifts:home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Mia")
        self.assertNotContains(response, "Sam")
        self.assertEqual(list(response.context["shifts"]), [self.this_week])

    def test_manager_without_team(self):
        Employee.objects.filter(user=self.manager).update(team=None)
        self.client.login(username="manager", password="pw")
        response = self.client.get(reverse("shifts:home"))
        self.assertContains(response, "not assigned to a team")


class GenerateShiftsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.manager = User.objects.create_user("manager", password="pw")
        cls.manager.groups.add(Group.objects.get(name="Shift Manager"))
        User.objects.create_user("plain", password="pw")
        cls.template = ShiftTemplate.objects.create(
            name="Weekly support", days_required=7
        )

    def post(self, **overrides):
        data = {
            "template": self.template.pk,
            "year": 2025,
            "start_quarter": 1,
            "quarter_count": 1,
        }
        data.update(overrides)
        return self.client.post(reverse("shifts:shift_generate"), data)

    def test_non_manager_is_redirected(self):
        self.client.login(username="plain", password="pw")
        self.assertRedirects(
            self.client.get(reverse("shifts:shift_generate")),
            reverse("shifts:home"),
            fetch_redirect_response=False,
        )
        self.post()
        self.assertEqual(Shift.objects.count(), 0)

    def test_one_quarter_tiles_period_and_clips_last_shift(self):
        self.client.login(username="manager", password="pw")
        self.assertRedirects(self.post(), reverse("shifts:shift_list"))
        shifts = list(Shift.objects.all())
        self.assertEqual(len(shifts), 13)  # 90 days / 7, rounded up
        self.assertEqual(shifts[0].start.date().isoformat(), "2025-01-01")
        self.assertEqual(shifts[-1].end.date().isoformat(), "2025-04-01")
        self.assertEqual(shifts[0].title, "Weekly support")

    def test_all_four_quarters_cover_the_year(self):
        self.client.login(username="manager", password="pw")
        self.post(quarter_count=4)
        self.assertEqual(Shift.objects.count(), 53)
        self.assertEqual(Shift.objects.last().end.date().isoformat(), "2026-01-01")

    def test_running_twice_creates_no_duplicates(self):
        self.client.login(username="manager", password="pw")
        self.post()
        self.post()
        self.assertEqual(Shift.objects.count(), 13)

    def test_quarters_past_year_end_rejected(self):
        self.client.login(username="manager", password="pw")
        response = self.post(start_quarter=3, quarter_count=3)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Shift.objects.count(), 0)


class HomeQuarterGroupingTests(TestCase):
    def test_all_shifts_grouped_by_quarter(self):
        user = get_user_model().objects.create_user("manager", password="pw")
        user.groups.add(Group.objects.get(name="Shift Manager"))
        template = ShiftTemplate.objects.create(name="Weekly", days_required=30)
        generate_shifts(template, 2025, 1, 2)
        self.client.login(username="manager", password="pw")
        response = self.client.get(reverse("shifts:home"))
        self.assertEqual(
            [q["label"] for q in response.context["quarters"]], ["Q1 2025", "Q2 2025"]
        )
        self.assertContains(response, "<h3>Q2 2025</h3>", html=True)


class PickShiftTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.employee = Employee.objects.create(
            user=User.objects.create_user("emp", password="pw")
        )
        now = timezone.now()
        cls.open_shift = Shift.objects.create(
            title="Open", start=now + timedelta(days=1), end=now + timedelta(days=2)
        )
        cls.taken = Shift.objects.create(
            title="Taken", start=now + timedelta(days=1), end=now + timedelta(days=2)
        )
        cls.past = Shift.objects.create(
            title="Past", start=now - timedelta(days=3), end=now - timedelta(days=2)
        )
        ShiftAssignment.objects.create(shift=cls.taken, employee=cls.employee)
        cls.url = reverse("shifts:shift_pick", args=[cls.open_shift.pk])

    def setUp(self):
        self.client.login(username="emp", password="pw")

    def test_home_lists_only_available_shifts_with_pick_link(self):
        response = self.client.get(reverse("shifts:home"))
        self.assertEqual(list(response.context["available_shifts"]), [self.open_shift])
        self.assertContains(response, self.url)

    def test_get_shows_confirmation_and_changes_nothing(self):
        response = self.client.get(self.url)
        self.assertContains(response, "Confirm")
        self.assertContains(response, reverse("shifts:home"))
        self.assertFalse(self.open_shift.assignments.exists())

    def test_post_assigns_current_user(self):
        response = self.client.post(self.url)
        self.assertRedirects(response, reverse("shifts:home"))
        self.assertTrue(
            ShiftAssignment.objects.filter(
                shift=self.open_shift, employee=self.employee
            ).exists()
        )

    def test_post_twice_does_not_duplicate(self):
        self.client.post(self.url)
        self.client.post(self.url)
        self.assertEqual(self.open_shift.assignments.count(), 1)

    def test_past_shift_not_pickable(self):
        url = reverse("shifts:shift_pick", args=[self.past.pk])
        self.assertEqual(self.client.post(url).status_code, 404)

    def test_user_without_employee_record_gets_404(self):
        get_user_model().objects.create_user("noemp", password="pw")
        self.client.login(username="noemp", password="pw")
        self.assertEqual(self.client.post(self.url).status_code, 404)

    def test_login_required(self):
        self.client.logout()
        self.assertEqual(self.client.post(self.url).status_code, 302)
        self.assertFalse(self.open_shift.assignments.exists())

    def test_shift_can_only_have_one_employee(self):
        other = Employee.objects.create(
            user=get_user_model().objects.create_user("other", password="pw")
        )
        ShiftAssignment.objects.create(shift=self.open_shift, employee=other)
        response = self.client.post(self.url)
        self.assertRedirects(response, reverse("shifts:home"))
        self.assertEqual(
            list(self.open_shift.assignments.values_list("employee", flat=True)),
            [other.pk],
        )
        home = self.client.get(reverse("shifts:home"))
        self.assertNotIn(self.open_shift, home.context["available_shifts"])

    def test_database_rejects_second_assignment(self):
        other = Employee.objects.create(
            user=get_user_model().objects.create_user("other", password="pw")
        )
        ShiftAssignment.objects.create(shift=self.open_shift, employee=other)
        with self.assertRaises(IntegrityError), transaction.atomic():
            ShiftAssignment.objects.create(
                shift=self.open_shift, employee=self.employee
            )


class GreetingTests(TestCase):
    def test_greeting_on_both_homes(self):
        User = get_user_model()
        emp = User.objects.create_user(
            "emp",
            email="emp@example.com",
            first_name="Eva",
            last_name="Lee",
            password="pw",
        )
        Employee.objects.create(user=emp)
        mgr = User.objects.create_user("mgr", password="pw")
        mgr.groups.add(Group.objects.get(name="Shift Manager"))
        for username, expected in (
            ("emp", "Hello, Eva Lee &lt;emp@example.com&gt;!"),
            ("mgr", "Hello, mgr!"),
        ):
            self.client.login(username=username, password="pw")
            self.assertContains(self.client.get(reverse("shifts:home")), expected)


class QuarterProgressTests(TestCase):
    def test_completed_and_required(self):
        User = get_user_model()
        team = Team.objects.create(name="A")
        emps = [
            Employee.objects.create(
                user=User.objects.create_user(f"u{i}", password="pw"), team=team
            )
            for i in range(3)
        ]
        Employee.objects.create(
            user=User.objects.create_user("lone", password="pw"),
            team=Team.objects.create(name="B"),
        )
        now = timezone.make_aware(timezone.datetime(2025, 5, 15, 12))
        # 7 shifts in Q2 2025: 2 done by u0, 1 upcoming for u0, 1 done by u1.
        shifts = [
            Shift.objects.create(
                title=f"s{i}",
                start=timezone.make_aware(timezone.datetime(2025, 4, 1 + i * 3)),
                end=timezone.make_aware(timezone.datetime(2025, 4, 2 + i * 3)),
            )
            for i in range(7)
        ]
        shifts[5].start = timezone.make_aware(timezone.datetime(2025, 5, 20))
        shifts[5].end = timezone.make_aware(timezone.datetime(2025, 5, 21))
        shifts[5].save()
        Shift.objects.create(  # different quarter, ignored
            title="q1",
            start=timezone.make_aware(timezone.datetime(2025, 3, 1)),
            end=timezone.make_aware(timezone.datetime(2025, 3, 2)),
        )
        for shift, emp in ((0, 0), (1, 0), (5, 0), (2, 1)):
            ShiftAssignment.objects.create(shift=shifts[shift], employee=emps[emp])
        progress = quarter_progress(emps[0], now=now)
        self.assertEqual(
            progress,
            {"quarter_label": "Q2 2025", "completed": 2, "required": 3, "remaining": 1},
        )  # ceil(7 / 3) = 3

    def test_no_team_returns_none(self):
        emp = Employee.objects.create(
            user=get_user_model().objects.create_user("x", password="pw")
        )
        self.assertIsNone(quarter_progress(emp))

    def test_shown_on_employee_home(self):
        team = Team.objects.create(name="A")
        user = get_user_model().objects.create_user("emp", password="pw")
        Employee.objects.create(user=user, team=team)
        self.client.login(username="emp", password="pw")
        self.assertContains(self.client.get(reverse("shifts:home")), "progress")


class ThemeToggleTests(TestCase):
    def test_toggle_and_assets_present_for_anonymous_and_logged_in(self):
        response = self.client.get(reverse("login"))
        self.assertContains(response, 'id="theme-toggle"')
        self.assertContains(response, "shifts/js/theme.js")
        get_user_model().objects.create_user("u", password="pw")
        self.client.login(username="u", password="pw")
        self.assertContains(
            self.client.get(reverse("shifts:home")), 'id="theme-toggle"'
        )
        self.assertEqual(self.client.get("/static/shifts/js/theme.js").status_code, 200)
