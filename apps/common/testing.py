"""Base class for API tests: no Redis and no worker are needed."""

from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.blog.models import Category, Post, Tag, User
from settings import celery_app

TEST_PASSWORD = "Str0ng-pass-987"


@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
)
class ApiTestCase(TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        celery_app.conf.task_always_eager = True  # .delay() runs the task at once

    @classmethod
    def tearDownClass(cls) -> None:
        celery_app.conf.task_always_eager = False
        super().tearDownClass()

    def setUp(self) -> None:
        cache.clear()
        self.client = APIClient()

    @staticmethod
    def make_user(email: str, **extra) -> User:
        return User.objects.create_user(email, TEST_PASSWORD, **extra)

    @staticmethod
    def token_for(user: User) -> str:
        return str(RefreshToken.for_user(user).access_token)

    def login_as(self, user: User) -> None:
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.token_for(user)}")

    @staticmethod
    def make_post(author: User, title: str = "Hello", **extra) -> Post:
        data = {"title": title, "slug": title.lower().replace(" ", "-"), "body": "text"}
        return Post.objects.create(author=author, **{**data, **extra})

    @staticmethod
    def make_category(name: str) -> Category:
        return Category.objects.create(name=name, slug=name.lower())

    @staticmethod
    def make_tag(name: str) -> Tag:
        return Tag.objects.create(name=name, slug=name.lower())
