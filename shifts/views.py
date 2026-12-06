from django.contrib.auth.mixins import LoginRequiredMixin
from django.utils import timezone
from django.views.generic import DetailView, ListView

from .models import Shift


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
