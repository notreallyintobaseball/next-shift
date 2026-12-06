from django.contrib import admin

from .models import Employee, Shift, ShiftAssignment


class ShiftAssignmentInline(admin.TabularInline):
    model = ShiftAssignment
    extra = 1


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = ("__str__", "role", "phone")
    search_fields = ("user__username", "user__first_name", "user__last_name", "role")


@admin.register(Shift)
class ShiftAdmin(admin.ModelAdmin):
    list_display = ("title", "location", "start", "end")
    list_filter = ("location",)
    search_fields = ("title", "location")
    inlines = [ShiftAssignmentInline]
