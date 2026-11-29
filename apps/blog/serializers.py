"""Serializers of the blog API."""

from rest_framework import serializers

from .models import Category, Comment, Post, Tag, User


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "slug"]


class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = ["id", "name", "slug"]


class AuthorSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "first_name", "last_name"]


class PostListSerializer(serializers.ModelSerializer):
    """The answer for a post in a list (author, category and tags are objects, not ids)."""

    author = AuthorSerializer(read_only=True)
    category = CategorySerializer(read_only=True)  # null if the post has no category
    tags = TagSerializer(many=True, read_only=True)
    # Comes from annotate() in the QuerySet, it is not a model field.
    comments_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Post
        fields = [
            "id",
            "title",
            "slug",
            "author",
            "category",
            "tags",
            "comments_count",
            "created_at",
        ]


class PostDetailSerializer(PostListSerializer):
    class Meta(PostListSerializer.Meta):
        fields = [*PostListSerializer.Meta.fields, "body", "updated_at"]


class PostWriteSerializer(serializers.ModelSerializer):
    """The input for POST and PATCH: the client sends ids of the category and the tags."""

    class Meta:
        model = Post
        fields = ["title", "body", "category", "tags", "status"]


class CommentSerializer(serializers.ModelSerializer):
    author = AuthorSerializer(read_only=True)

    class Meta:
        model = Comment
        fields = ["id", "author", "body", "created_at"]


class CommentCreateSerializer(serializers.ModelSerializer):
    """The input for a new comment: only the body."""

    class Meta:
        model = Comment
        fields = ["body"]
