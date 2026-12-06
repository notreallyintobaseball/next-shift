import os

from django.conf import settings
from django.contrib import admin
from django.contrib.staticfiles.views import serve as serve_static
from django.urls import include, path, re_path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("django.contrib.auth.urls")),
    path("", include("shifts.urls")),
]

# Serve static files from the app finders everywhere except production,
# where a web server or CDN is expected to do it.
if os.environ.get("ENV") != "prd":
    urlpatterns += [
        re_path(
            r"^%s(?P<path>.*)$" % settings.STATIC_URL.lstrip("/"),
            serve_static,
            {"insecure": True},
        ),
    ]
