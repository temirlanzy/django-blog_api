from django.core import mail

from apps.common.testing import ApiTestCase

from .models import Comment, Post

POSTS = "/api/blog/v1/posts"


class CategoryAndTagTests(ApiTestCase):
    def test_lists_are_sorted_open_and_cached(self) -> None:
        self.make_category("Python")
        self.make_category("Django")
        with self.assertNumQueries(1):
            response = self.client.get("/api/blog/v1/categories")
        self.assertEqual([c["name"] for c in response.data], ["Django", "Python"])
        self.assertEqual(set(response.data[0]), {"id", "name", "slug"})
        with self.assertNumQueries(0):  # the second request is answered from the cache
            self.client.get("/api/blog/v1/categories")

    def test_only_list_exists(self) -> None:
        self.make_tag("api")
        self.assertEqual(self.client.get("/api/blog/v1/tags").status_code, 200)
        self.assertEqual(self.client.get("/api/blog/v1/tags/1").status_code, 404)


class PostReadTests(ApiTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.author = self.make_user("author@example.com", first_name="Ann", last_name="Lee")

    def test_list_has_only_published_newest_first_with_pages(self) -> None:
        for number in range(12):
            self.make_post(self.author, f"Post {number}", status=Post.Status.PUBLISHED)
        self.make_post(self.author, "Secret draft")
        response = self.client.get(POSTS)
        self.assertEqual(response.data["count"], 12)
        self.assertEqual(len(response.data["results"]), 10)
        self.assertEqual(response.data["results"][0]["title"], "Post 11")
        self.assertIn("?page=2", response.data["next"])
        self.assertEqual(len(self.client.get(f"{POSTS}?page=2").data["results"]), 2)

    def test_list_has_no_n_plus_one(self) -> None:
        category, tag = self.make_category("Django"), self.make_tag("api")
        for number in range(5):
            post = self.make_post(
                self.author, f"P{number}", status=Post.Status.PUBLISHED, category=category
            )
            post.tags.add(tag)
            Comment.objects.create(post=post, author=self.author, body="hi")
        with self.assertNumQueries(3):  # count + posts + tags
            response = self.client.get(POSTS)
        item = response.data["results"][0]
        self.assertEqual(item["comments_count"], 1)
        self.assertEqual(item["category"]["slug"], "django")
        self.assertEqual(item["author"]["first_name"], "Ann")

    def test_category_filter(self) -> None:
        django = self.make_category("Django")
        self.make_post(self.author, "In", status=Post.Status.PUBLISHED, category=django)
        self.make_post(self.author, "Out", status=Post.Status.PUBLISHED)
        self.assertEqual(self.client.get(f"{POSTS}?category=django").data["count"], 1)
        self.assertEqual(self.client.get(f"{POSTS}?category=nope").data["results"], [])

    def test_post_without_category_has_null(self) -> None:
        post = self.make_post(self.author, status=Post.Status.PUBLISHED)
        data = self.client.get(f"{POSTS}/{post.pk}").data
        self.assertIsNone(data["category"])
        self.assertIn("body", data)
        self.assertIn("updated_at", data)

    def test_draft_is_visible_only_for_its_author(self) -> None:
        draft = self.make_post(self.author)
        self.assertEqual(self.client.get(f"{POSTS}/{draft.pk}").status_code, 404)
        self.login_as(self.make_user("other@example.com", is_staff=True))
        self.assertEqual(self.client.get(f"{POSTS}/{draft.pk}").status_code, 404)
        self.login_as(self.author)
        self.assertEqual(self.client.get(f"{POSTS}/{draft.pk}").status_code, 200)

    def test_bad_ids_never_give_500(self) -> None:
        for bad in ["abc", "-1", "0", "9" * 40, "1.5"]:
            self.assertEqual(self.client.get(f"{POSTS}/{bad}").status_code, 404, bad)


class PostWriteTests(ApiTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.author = self.make_user("author@example.com")
        self.other = self.make_user("other@example.com")
        self.category = self.make_category("Django")
        self.tag = self.make_tag("api")
        self.body = {
            "title": "My first API post",
            "body": "Text.",
            "category": self.category.pk,
            "tags": [self.tag.pk],
            "status": "draft",
        }

    def test_create_needs_a_token(self) -> None:
        self.assertEqual(self.client.post(POSTS, self.body, format="json").status_code, 401)

    def test_create_sets_author_unique_slug_and_returns_objects(self) -> None:
        self.login_as(self.author)
        first = self.client.post(POSTS, {**self.body, "author": 999, "slug": "x"}, format="json")
        second = self.client.post(POSTS, self.body, format="json")
        self.assertEqual(first.status_code, 201)
        self.assertEqual(first.data["author"]["id"], self.author.pk)
        self.assertEqual(first.data["slug"], "my-first-api-post")
        self.assertEqual(second.data["slug"], "my-first-api-post-2")
        self.assertEqual(first.data["category"]["name"], "Django")
        self.assertEqual(first.data["tags"][0]["name"], "api")

    def test_wrong_data_is_400(self) -> None:
        self.login_as(self.author)
        for patch in [
            {"title": ""},
            {"category": 999},
            {"category": 10**30},
            {"tags": [999]},
            {"status": "zzz"},
        ]:
            response = self.client.post(POSTS, {**self.body, **patch}, format="json")
            self.assertEqual(response.status_code, 400, patch)

    def test_patch_and_delete_rules(self) -> None:
        post = self.make_post(self.author, status=Post.Status.PUBLISHED)
        url = f"{POSTS}/{post.pk}"
        self.assertEqual(self.client.patch(url, {"title": "x"}, format="json").status_code, 401)

        self.login_as(self.other)
        self.assertEqual(self.client.patch(url, {"title": "x"}, format="json").status_code, 403)
        self.assertEqual(self.client.delete(url).status_code, 403)

        self.login_as(self.author)
        response = self.client.patch(url, {"title": "New title"}, format="json")
        self.assertEqual((response.status_code, response.data["slug"]), (200, "hello"))
        self.assertEqual(self.client.delete(url).status_code, 204)

    def test_staff_can_delete_but_not_change(self) -> None:
        post = self.make_post(self.author, status=Post.Status.PUBLISHED)
        self.login_as(self.make_user("staff@example.com", is_staff=True))
        self.assertEqual(self.client.patch(f"{POSTS}/{post.pk}", {"title": "x"}).status_code, 403)
        self.assertEqual(self.client.delete(f"{POSTS}/{post.pk}").status_code, 204)

    def test_other_users_draft_is_404_not_403(self) -> None:
        draft = self.make_post(self.author)
        self.login_as(self.other)
        self.assertEqual(self.client.patch(f"{POSTS}/{draft.pk}", {"title": "x"}).status_code, 404)
        self.assertEqual(self.client.delete(f"{POSTS}/{draft.pk}").status_code, 404)


class CommentTests(ApiTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.author = self.make_user("author@example.com")
        self.reader = self.make_user("reader@example.com", first_name="Bob", last_name="Stone")
        self.post = self.make_post(self.author, "Great topic", status=Post.Status.PUBLISHED)
        self.url = f"{POSTS}/{self.post.pk}/comments"

    def test_any_logged_in_user_can_comment_and_author_gets_an_email(self) -> None:
        self.assertEqual(self.client.post(self.url, {"body": "x"}).status_code, 401)
        self.login_as(self.reader)
        response = self.client.post(self.url, {"body": "Great post!"}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(set(response.data), {"id", "author", "body", "created_at"})
        self.assertEqual(len(mail.outbox), 1)
        email = mail.outbox[0]
        self.assertEqual(email.subject, 'New comment on "Great topic"')
        self.assertEqual(email.to, ["author@example.com"])
        self.assertIn("Bob Stone", email.body)
        self.assertIn("Great post!", email.body)

    def test_comment_on_own_post_sends_no_email(self) -> None:
        self.login_as(self.author)
        self.assertEqual(
            self.client.post(self.url, {"body": "mine"}, format="json").status_code, 201
        )
        self.assertEqual(len(mail.outbox), 0)

    def test_empty_body_is_400_and_draft_is_404(self) -> None:
        self.login_as(self.reader)
        self.assertEqual(self.client.post(self.url, {"body": ""}, format="json").status_code, 400)
        draft = self.make_post(self.author, "Draft one")
        self.login_as(self.author)
        self.assertEqual(self.client.get(f"{POSTS}/{draft.pk}/comments").status_code, 404)
        self.assertEqual(
            self.client.post(
                f"{POSTS}/{draft.pk}/comments", {"body": "x"}, format="json"
            ).status_code,
            404,
        )

    def test_list_is_oldest_first_without_n_plus_one(self) -> None:
        for number in range(5):
            Comment.objects.create(post=self.post, author=self.reader, body=f"c{number}")
        with self.assertNumQueries(3):  # the post + its tags + the comments with authors
            response = self.client.get(self.url)
        self.assertEqual([c["body"] for c in response.data], [f"c{n}" for n in range(5)])
