from apps.blog.models import User
from apps.common.testing import TEST_PASSWORD, ApiTestCase

REGISTER = "/api/auths/v1/users/register"
LOGIN = "/api/auths/v1/users/login"
REFRESH = "/api/auths/v1/token/refresh"
ME = "/api/auths/v1/users/me"
INVALID = {"non_field_errors": ["Invalid email or password."]}


class RegisterTests(ApiTestCase):
    def register(self, **extra):
        data = {"email": "emily@example.com", "password": TEST_PASSWORD, **extra}
        return self.client.post(REGISTER, data, format="json")

    def test_creates_user_without_password_in_answer(self) -> None:
        response = self.register(first_name="Emily", last_name="Johnson")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(set(response.data), {"id", "email", "first_name", "last_name"})
        user = User.objects.get(email="emily@example.com")
        self.assertNotEqual(user.password, TEST_PASSWORD)  # hashed
        self.assertTrue(user.check_password(TEST_PASSWORD))

    def test_email_is_saved_in_lower_case_and_unique_ignoring_case(self) -> None:
        self.assertEqual(
            self.register(email="Emily@Example.com").data["email"], "emily@example.com"
        )
        self.assertEqual(self.register(email="EMILY@example.com").status_code, 400)
        self.assertEqual(User.objects.count(), 1)

    def test_password_validators(self) -> None:
        response = self.register(password="12345678")
        self.assertEqual(response.status_code, 400)
        self.assertIn("password", response.data)

    def test_wrong_data_is_400(self) -> None:
        self.assertEqual(self.register(email="not-an-email").status_code, 400)
        self.assertEqual(self.client.post(REGISTER, {}, format="json").status_code, 400)


class LoginTests(ApiTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.user = self.make_user("emily@example.com", first_name="Emily")

    def test_tokens_are_in_headers_not_in_body(self) -> None:
        response = self.client.post(
            LOGIN, {"email": "EMILY@example.com", "password": TEST_PASSWORD}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.data), {"id", "email", "first_name", "last_name"})
        self.assertTrue(response["X-Access-Token"])
        self.assertTrue(response["X-Refresh-Token"])

    def test_every_failure_has_the_same_message(self) -> None:
        inactive = self.make_user("off@example.com", is_active=False)
        for email, password in [
            ("emily@example.com", "wrong"),
            ("nobody@example.com", TEST_PASSWORD),
            (inactive.email, TEST_PASSWORD),
        ]:
            response = self.client.post(
                LOGIN, {"email": email, "password": password}, format="json"
            )
            self.assertEqual((response.status_code, response.data), (400, INVALID))

    def test_refresh_gives_new_access_token_in_header(self) -> None:
        login = self.client.post(
            LOGIN, {"email": self.user.email, "password": TEST_PASSWORD}, format="json"
        )
        response = self.client.post(REFRESH, {"refresh": login["X-Refresh-Token"]}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response["X-Access-Token"])
        self.assertEqual(response.data, {})
        self.assertEqual(
            self.client.post(REFRESH, {"refresh": "bad"}, format="json").status_code, 401
        )


class MeTests(ApiTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.user = self.make_user("emily@example.com")

    def test_needs_a_token(self) -> None:
        self.assertEqual(self.client.get(ME).status_code, 401)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer garbage")
        self.assertEqual(self.client.get(ME).status_code, 401)

    def test_get_and_patch_only_names(self) -> None:
        self.login_as(self.user)
        self.assertEqual(self.client.get(ME).data["email"], "emily@example.com")
        response = self.client.patch(
            ME, {"first_name": "Em", "last_name": "J", "email": "hacker@example.com"}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual((self.user.first_name, self.user.last_name), ("Em", "J"))
        self.assertEqual(self.user.email, "emily@example.com")

    def test_inactive_user_token_is_rejected(self) -> None:
        self.login_as(self.user)
        User.objects.filter(pk=self.user.pk).update(is_active=False)
        self.assertEqual(self.client.get(ME).status_code, 401)
