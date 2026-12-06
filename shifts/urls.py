from django.urls import path

from . import views

app_name = "shifts"

urlpatterns = [
    path("", views.ShiftListView.as_view(), name="shift_list"),
    path("mine/", views.MyShiftListView.as_view(), name="my_shifts"),
    path("<int:pk>/", views.ShiftDetailView.as_view(), name="shift_detail"),
]
