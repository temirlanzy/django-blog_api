"""Serializers of the users API."""

from typing import Any

from django.contrib.auth import password_validation
from django.contrib.auth.hashers import make_password
from django.db import IntegrityError
from rest_framework import serializers

from apps.blog.models import User

from .constants import EMAIL_TAKEN_MESSAGE, INVALID_CREDENTIALS_MESSAGE, PASSWORD_MAX_LENGTH


class UserSerializer(serializers.ModelSerializer):
    """Public data of a user. Never contains the password."""

    class Meta:
        model = User
        fields = ["id", "email", "first_name", "last_name"]
        read_only_fields = fields


class RegisterSerializer(serializers.ModelSerializer):
    # Declared by hand: the automatic field would check uniqueness BEFORE .lower().
    email = serializers.EmailField()

    class Meta:
        model = User
        fields = ["id", "email", "first_name", "last_name", "password"]
        read_only_fields = ["id"]
        extra_kwargs = {
            "password": {"write_only": True, "max_length": PASSWORD_MAX_LENGTH},
        }

    def validate_email(self, value: str) -> str:
        email = value.lower()
        if User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError(EMAIL_TAKEN_MESSAGE)
        return email

    def validate_password(self, value: str) -> str:
        # Raises Django's ValidationError; inside validate_<field>() DRF turns it into 400.
        password_validation.validate_password(value)
        return value

    def create(self, validated_data: dict[str, Any]) -> User:
        try:
            # create_user() hashes the password; plain create() would save it as text.
            return User.objects.create_user(**validated_data)
        except IntegrityError as exc:  # two requests with the same email at the same time
            raise serializers.ValidationError({"email": [EMAIL_TAKEN_MESSAGE]}) from exc


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(max_length=PASSWORD_MAX_LENGTH, trim_whitespace=False)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        user = User.objects.filter(email__iexact=attrs["email"]).first()
        if user is None:
            # Hash anyway, so the answer time does not show if the email exists.
            make_password(attrs["password"])
            raise serializers.ValidationError(INVALID_CREDENTIALS_MESSAGE)
        # check_password() is True for an inactive user too: check is_active ourselves.
        if not user.check_password(attrs["password"]) or not user.is_active:
            raise serializers.ValidationError(INVALID_CREDENTIALS_MESSAGE)
        attrs["user"] = user
        return attrs


class ProfileUpdateSerializer(serializers.ModelSerializer):
    """PATCH /users/me: only the names. An `email` in the body is ignored."""

    class Meta:
        model = User
        fields = ["first_name", "last_name"]
