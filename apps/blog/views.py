"""Blog API: categories, tags, posts, comments."""

import logging

from kombu.exceptions import OperationalError
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import SAFE_METHODS, AllowAny, BasePermission, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.viewsets import ViewSet

from apps.common.mixins import ValidatedDataMixin

from .constants import CATEGORIES_CACHE_KEY, POSTS_PAGE_SIZE, TAGS_CACHE_KEY
from .mixins import CachedListMixin, PostLookupMixin
from .models import Category, Post, Tag
from .permissions import IsAuthorOrStaffForDelete
from .serializers import (
    CategorySerializer,
    CommentCreateSerializer,
    CommentSerializer,
    PostDetailSerializer,
    PostListSerializer,
    PostWriteSerializer,
    TagSerializer,
)
from .slugs import build_unique_slug
from .tasks import send_new_comment_email

logger = logging.getLogger(__name__)

CATEGORY_QUERY_PARAM = "category"


class CategoryViewSet(CachedListMixin, ViewSet):
    permission_classes = [AllowAny]
    cache_key = CATEGORIES_CACHE_KEY
    serializer_class = CategorySerializer

    def get_queryset(self):
        return Category.objects.order_by("name")


class TagViewSet(CachedListMixin, ViewSet):
    permission_classes = [AllowAny]
    cache_key = TAGS_CACHE_KEY
    serializer_class = TagSerializer

    def get_queryset(self):
        return Tag.objects.order_by("name")


class PostPagination(PageNumberPagination):
    page_size = POSTS_PAGE_SIZE


class PostViewSet(ValidatedDataMixin, PostLookupMixin, ViewSet):
    def get_permissions(self) -> list[BasePermission]:
        # Reading is open. Everything else needs a token (the default IsAuthenticated).
        if self.request.method in SAFE_METHODS:
            return [AllowAny()]
        if self.action in ("partial_update", "destroy"):
            return [IsAuthenticated(), IsAuthorOrStaffForDelete()]
        return [IsAuthenticated()]

    # ------------------------------------------------------------------ read
    def list(self, request: Request) -> Response:
        queryset = (
            self.posts_queryset()
            .filter(status=Post.Status.PUBLISHED)
            .order_by("-created_at", "-id")  # pagination needs a stable order
        )
        category_slug = request.query_params.get(CATEGORY_QUERY_PARAM)
        if category_slug:
            queryset = queryset.filter(category__slug=category_slug)

        paginator = PostPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(PostListSerializer(page, many=True).data)

    def retrieve(self, request: Request, pk: str) -> Response:
        post = self.get_post(request, pk)
        return Response(PostDetailSerializer(post).data)

    # ----------------------------------------------------------------- write
    def create(self, request: Request) -> Response:
        serializer = self.validated(PostWriteSerializer, request.data)
        slug = build_unique_slug(
            serializer.validated_data["title"],
            lambda candidate: Post.objects.filter(slug=candidate).exists(),
        )
        post = serializer.save(author=request.user, slug=slug)
        answer = PostDetailSerializer(self.posts_queryset().get(pk=post.pk))
        return Response(answer.data, status=status.HTTP_201_CREATED)

    def partial_update(self, request: Request, pk: str) -> Response:
        post = self.get_post(request, pk)
        # A plain ViewSet does not call this by itself.
        self.check_object_permissions(request, post)
        self.validated(PostWriteSerializer, request.data, instance=post, partial=True).save()
        answer = PostDetailSerializer(self.posts_queryset().get(pk=post.pk))
        return Response(answer.data)

    def destroy(self, request: Request, pk: str) -> Response:
        post = self.get_post(request, pk)
        self.check_object_permissions(request, post)
        post.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    # -------------------------------------------------------------- comments
    @action(detail=True, methods=["get", "post"], url_path="comments")
    def comments(self, request: Request, pk: str) -> Response:
        # Only published posts have comments. Do not call check_object_permissions()
        # here: any logged-in user may comment, not only the author of the post.
        post = self.get_post(request, pk, published_only=True)

        if request.method == "POST":
            serializer = self.validated(CommentCreateSerializer, request.data)
            comment = serializer.save(post=post, author=request.user)
            self._notify_post_author(comment.id)
            return Response(CommentSerializer(comment).data, status=status.HTTP_201_CREATED)

        comments = post.comments.select_related("author").order_by("created_at", "id")
        return Response(CommentSerializer(comments, many=True).data)

    @staticmethod
    def _notify_post_author(comment_id: int) -> None:
        """Put the email task into the queue. The comment is already saved: if Redis
        is down we only log it, the client still gets 201."""
        try:
            send_new_comment_email.delay(comment_id)
        except OperationalError:
            logger.exception("Could not queue the email for comment %s.", comment_id)
