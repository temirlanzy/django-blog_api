from django.urls import include, path
from rest_framework.routers import SimpleRouter

from .views import HeaderTokenRefreshView, UserViewSet

router = SimpleRouter(trailing_slash=False)  # URLs have no / at the end
router.register("users", UserViewSet, basename="users")

urlpatterns = [
    path("", include(router.urls)),
    path("token/refresh", HeaderTokenRefreshView.as_view(), name="token-refresh"),
]
