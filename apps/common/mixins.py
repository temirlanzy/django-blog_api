"""Code shared by the views of different apps."""

from typing import Any

from rest_framework.serializers import BaseSerializer


class ValidatedDataMixin:
    """Check the data with a serializer or answer 400 (written once for all views)."""

    @staticmethod
    def validated(
        serializer_class: type[BaseSerializer], data: Any, instance: Any = None, **kwargs: Any
    ) -> BaseSerializer:
        serializer = serializer_class(instance, data=data, **kwargs)
        serializer.is_valid(raise_exception=True)  # raises ValidationError -> 400
        return serializer
