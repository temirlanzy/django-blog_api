"""Code shared by the blog views."""

import re
from typing import Any

from django.core.cache import cache
from django.db.models import Count, Q, QuerySet
from rest_framework.exceptions import NotFound
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer

from .constants import CACHE_TIMEOUT_SECONDS, POST_ID_MAX_DIGITS, POST_NOT_FOUND_MESSAGE
from .models import Post

POST_ID_PATTERN = re.compile(rf"[0-9]{{1,{POST_ID_MAX_DIGITS}}}")


class PostLookupMixin:
    """Find a post or answer 404 (written once for every endpoint with a post id)."""

    @staticmethod
    def posts_queryset() -> QuerySet[Post]:
        """Posts with everything the serializers need: no N+1 queries."""
        return (
            Post.objects.select_related("author", "category")
            .prefetch_related("tags")
            .annotate(comments_count=Count("comments"))
        )

    def get_post(self, request: Request, pk: str, *, published_only: bool = False) -> Post:
        """A draft exists only for its author. For everyone else it is a 404."""
        if not POST_ID_PATTERN.fullmatch(pk):  # "abc", "-1", "9" * 50 ...
            raise NotFound(POST_NOT_FOUND_MESSAGE)

        queryset = self.posts_queryset().filter(pk=int(pk))
        if published_only:
            queryset = queryset.filter(status=Post.Status.PUBLISHED)
        else:
            visible = Q(status=Post.Status.PUBLISHED)
            if request.user.is_authenticated:  # AnonymousUser cannot be used in a filter
                visible |= Q(author=request.user)
            queryset = queryset.filter(visible)

        post = queryset.first()
        if post is None:
            raise NotFound(POST_NOT_FOUND_MESSAGE)
        return post


class CachedListMixin:
    """list() that looks in the cache first and reads the database only on a miss."""

    cache_key: str
    serializer_class: type[BaseSerializer]

    def get_queryset(self) -> QuerySet[Any]:
        raise NotImplementedError

    def list(self, request: Request) -> Response:
        data = cache.get(self.cache_key)
        if data is None:
            serializer = self.serializer_class(self.get_queryset(), many=True)
            # Plain dicts: serializer.data (ReturnList) keeps a link to the serializer.
            data = [dict(item) for item in serializer.data]
            cache.set(self.cache_key, data, CACHE_TIMEOUT_SECONDS)
        return Response(data)
