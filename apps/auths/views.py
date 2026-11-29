"""Users and JWT endpoints."""

from typing import Any

from rest_framework import status
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.viewsets import ViewSet
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from apps.blog.models import User
from apps.common.mixins import ValidatedDataMixin

from .constants import ACCESS_TOKEN_HEADER, REFRESH_TOKEN_HEADER
from .serializers import (
    LoginSerializer,
    ProfileUpdateSerializer,
    RegisterSerializer,
    UserSerializer,
)

# Open endpoints must not fail because of an old token in the Authorization header.
PUBLIC = {"permission_classes": [AllowAny], "authentication_classes": []}


class UserViewSet(ValidatedDataMixin, ViewSet):
    @action(detail=False, methods=["post"], **PUBLIC)
    def register(self, request: Request) -> Response:
        serializer = self.validated(RegisterSerializer, request.data)
        user = serializer.save()
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["post"], **PUBLIC)
    def login(self, request: Request) -> Response:
        serializer = self.validated(LoginSerializer, request.data)
        user: User = serializer.validated_data["user"]
        refresh = RefreshToken.for_user(user)
        # Tokens go in the headers, the body has only the user's data.
        return Response(
            UserSerializer(user).data,
            headers={
                ACCESS_TOKEN_HEADER: str(refresh.access_token),
                REFRESH_TOKEN_HEADER: str(refresh),
            },
        )

    @action(detail=False, methods=["get"])
    def me(self, request: Request) -> Response:
        return Response(UserSerializer(request.user).data)

    @me.mapping.patch
    def update_me(self, request: Request) -> Response:
        serializer = self.validated(
            ProfileUpdateSerializer, request.data, instance=request.user, partial=True
        )
        user = serializer.save()
        return Response(UserSerializer(user).data)


class HeaderTokenRefreshView(TokenRefreshView):
    """Like the ready view, but the new access token comes in the header, not in the body."""

    def post(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        response = super().post(request, *args, **kwargs)
        response[ACCESS_TOKEN_HEADER] = response.data.pop("access")
        response.data = {}
        return response
