"""URL configuration."""

from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auths/v1/", include("apps.auths.urls")),
    path("api/blog/v1/", include("apps.blog.urls")),
    path("", RedirectView.as_view(url="/admin/", permanent=False)),
]
