"""Object permissions of the posts API."""

from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView

from .models import Post


class IsAuthorOrStaffForDelete(BasePermission):
    """Reading: everyone. Changing: the author. Deleting: the author or a staff user."""

    def has_object_permission(self, request: Request, view: APIView, obj: Post) -> bool:
        if request.method in SAFE_METHODS:
            return True
        if obj.author_id == request.user.id:
            return True
        return request.method == "DELETE" and bool(request.user.is_staff)
