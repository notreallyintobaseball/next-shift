from django.contrib import admin

from .models import Employee, Shift, ShiftAssignment, ShiftTemplate, Team


class ShiftAssignmentInline(admin.TabularInline):
    model = ShiftAssignment
    extra = 1


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    search_fields = ("name",)


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = ("__str__", "team", "role", "phone")
    list_filter = ("team",)
    search_fields = ("user__username", "user__first_name", "user__last_name", "role")


@admin.register(Shift)
class ShiftAdmin(admin.ModelAdmin):
    list_display = ("title", "location", "start", "end")
    list_filter = ("location",)
    search_fields = ("title", "location")
    inlines = [ShiftAssignmentInline]


@admin.register(ShiftTemplate)
class ShiftTemplateAdmin(admin.ModelAdmin):
    list_display = ("name", "days_required", "are_days_consecutives")
    search_fields = ("name",)
