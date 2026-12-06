from django.urls import path

from . import views

app_name = "shifts"

urlpatterns = [
    path("", views.HomeView.as_view(), name="home"),
    path("shifts/generate/", views.GenerateShiftsView.as_view(), name="shift_generate"),
    path("shifts/", views.ShiftListView.as_view(), name="shift_list"),
    path("mine/", views.MyShiftListView.as_view(), name="my_shifts"),
    path("<int:pk>/pick/", views.ShiftPickView.as_view(), name="shift_pick"),
    path("<int:pk>/", views.ShiftDetailView.as_view(), name="shift_detail"),
]
