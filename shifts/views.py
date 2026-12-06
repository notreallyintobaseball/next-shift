from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views.generic import DetailView, FormView, ListView, TemplateView

from .forms import GenerateShiftsForm
from .models import Employee, Shift, ShiftAssignment
from .services import generate_shifts, quarter_progress

SHIFT_MANAGER_GROUP = "Shift Manager"


def current_week_bounds():
    """Return (start, end) of the current week, Monday 00:00 to next Monday 00:00."""
    today = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    start = today - timedelta(days=today.weekday())
    return start, start + timedelta(days=7)


def group_shifts_by_quarter(shifts):
    """Group shifts (ordered by start) into [{"label": "Q1 2025", "shifts": [...]}]."""
    groups = []
    for shift in shifts:
        start = timezone.localtime(shift.start)
        label = f"Q{(start.month - 1) // 3 + 1} {start.year}"
        if not groups or groups[-1]["label"] != label:
            groups.append({"label": label, "shifts": []})
        groups[-1]["shifts"].append(shift)
    return groups


def available_shifts_for():
    """Upcoming shifts that no employee has picked yet."""
    return Shift.objects.filter(
        end__gte=timezone.now(), assignments__isnull=True
    ).order_by("start")


class ShiftManagerRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return self.request.user.groups.filter(name=SHIFT_MANAGER_GROUP).exists()

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            return redirect("shifts:home")
        return super().handle_no_permission()


class HomeView(LoginRequiredMixin, TemplateView):
    """Shift managers see their team and its weekly schedule; others get the shift list."""

    def is_shift_manager(self):
        return self.request.user.groups.filter(name=SHIFT_MANAGER_GROUP).exists()

    def get_template_names(self):
        if self.is_shift_manager():
            return ["shifts/manager_home.html"]
        return ["shifts/employee_home.html"]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if not self.is_shift_manager():
            context["available_shifts"] = available_shifts_for()
            employee = (
                Employee.objects.filter(user=self.request.user)
                .select_related("team")
                .first()
            )
            context["progress"] = quarter_progress(employee)
            return context
        employee = (
            Employee.objects.filter(user=self.request.user)
            .select_related("team")
            .first()
        )
        team = employee.team if employee else None
        week_start, week_end = current_week_bounds()
        context["quarters"] = group_shifts_by_quarter(
            Shift.objects.order_by("start").prefetch_related("assignments")
        )
        context.update(
            team=team, week_start=week_start, week_end=week_end - timedelta(days=1)
        )
        if team is None:
            context.update(team_employees=[], shifts=[])
            return context
        context["team_employees"] = team.employees.select_related("user")
        context["shifts"] = (
            Shift.objects.filter(
                start__lt=week_end,
                end__gte=week_start,
                assignments__employee__team=team,
            )
            .distinct()
            .prefetch_related("assignments__employee__user")
        )
        return context


class ShiftListView(LoginRequiredMixin, ListView):
    model = Shift
    context_object_name = "shifts"

    def get_queryset(self):
        return Shift.objects.filter(end__gte=timezone.now()).prefetch_related(
            "assignments__employee__user"
        )


class MyShiftListView(LoginRequiredMixin, ListView):
    model = Shift
    context_object_name = "shifts"
    template_name = "shifts/my_shifts.html"

    def get_queryset(self):
        return Shift.objects.filter(
            assignments__employee__user=self.request.user,
            end__gte=timezone.now(),
        )


class ShiftDetailView(LoginRequiredMixin, DetailView):
    model = Shift
    context_object_name = "shift"

    def get_queryset(self):
        return Shift.objects.prefetch_related("assignments__employee__user")


class GenerateShiftsView(ShiftManagerRequiredMixin, FormView):
    form_class = GenerateShiftsForm
    template_name = "shifts/generate_shifts.html"

    def form_valid(self, form):
        data = form.cleaned_data
        created = generate_shifts(
            data["template"], data["year"], data["start_quarter"], data["quarter_count"]
        )
        messages.success(self.request, f"Created {len(created)} shifts.")
        return redirect("shifts:shift_list")


class ShiftPickView(LoginRequiredMixin, TemplateView):
    """Ask an employee to confirm, then assign them to the shift on POST."""

    template_name = "shifts/shift_pick.html"

    def setup(self, request, *args, **kwargs):
        super().setup(request, *args, **kwargs)
        self.shift_pk = kwargs["pk"]

    def get_shift(self):
        return get_object_or_404(Shift, pk=self.shift_pk, end__gte=timezone.now())

    def get_employee(self):
        return get_object_or_404(Employee, user=self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["shift"] = self.get_shift()
        return context

    def get(self, request, *args, **kwargs):
        self.get_employee()
        return super().get(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        shift, employee = self.get_shift(), self.get_employee()
        try:
            with transaction.atomic():
                ShiftAssignment.objects.create(shift=shift, employee=employee)
        except IntegrityError:
            assigned_to_me = shift.assignments.filter(employee=employee).exists()
            messages.info(
                request,
                (
                    "You are already assigned to this shift."
                    if assigned_to_me
                    else "Another employee has already picked this shift."
                ),
            )
        else:
            messages.success(request, f"You picked {shift}.")
        return redirect("shifts:home")
