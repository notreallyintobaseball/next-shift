from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models


class Team(models.Model):
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return str(self.name)


class Employee(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="employee",
    )
    team = models.ForeignKey(
        Team,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employees",
    )
    role = models.CharField(max_length=100, blank=True)
    phone = models.CharField(max_length=30, blank=True)

    class Meta:
        ordering = ["user__last_name", "user__first_name"]

    def __str__(self):
        return self.user.get_full_name() or self.user.get_username()


class ShiftTemplate(models.Model):
    name = models.CharField(max_length=100, unique=True)
    days_required = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1)],
        help_text="Number of days a shift created from this template needs.",
    )
    are_days_consecutives = models.BooleanField(
        default=False,
        help_text="Whether the selected days must be consecutive.",
    )

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Shift(models.Model):
    title = models.CharField(max_length=100)
    location = models.CharField(max_length=100, blank=True)
    start = models.DateTimeField()
    end = models.DateTimeField()
    notes = models.TextField(blank=True)
    employees = models.ManyToManyField(
        Employee, through="ShiftAssignment", related_name="shifts"
    )

    class Meta:
        ordering = ["start"]

    def clean(self):
        if self.start and self.end and self.end <= self.start:
            raise ValidationError("End must be after start.")

    def __str__(self):
        return f"{self.title} ({self.start:%Y-%m-%d %H:%M})"


class ShiftAssignment(models.Model):
    shift = models.ForeignKey(
        Shift, on_delete=models.CASCADE, related_name="assignments"
    )
    employee = models.ForeignKey(
        Employee, on_delete=models.CASCADE, related_name="assignments"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["shift"], name="unique_employee_per_shift")
        ]

    def __str__(self):
        return f"{self.employee} -> {self.shift}"
