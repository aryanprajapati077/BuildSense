from .base import PASSWORD, BaseCase, User

NEW = "Team!Passw0rd9"


class TeamAccessTests(BaseCase):
    def create(self, pages=("listings",), expect=201, **extra):
        return self.api(self.admin, "post", "admin/team/", {
            "full_name": "Ria Sen", "email": "Ria@test.dev", "password": NEW, "level": "admin",
            "pages": list(pages), **extra}, expect=expect)

    def login(self, email="ria@test.dev", password=NEW, expect=200):
        """Real token auth: force_authenticate would skip the page check."""
        self.client.force_authenticate(None)
        self.client.credentials()
        response = self.client.post("/api/auth/login/", {"email": email, "password": password}, format="json")
        self.assertEqual(response.status_code, expect, response.data)
        if expect == 200:
            self.client.credentials(HTTP_AUTHORIZATION=f"Token {response.data['token']}")
        return response.data

    def status(self, method, url, data=None):
        return getattr(self.client, method)(f"/api/{url}", data, format="json").status_code

    def ready_member(self, pages):
        self.create(pages)
        User.objects.filter(email="ria@test.dev").update(must_change_password=False)
        return self.login()

    def test_temporary_password_must_be_changed_first(self):
        self.create()
        self.assertTrue(self.login()["user"]["must_change_password"])
        self.assertEqual(self.status("get", "properties/"), 403)
        same = {"current_password": NEW, "new_password": NEW}
        self.assertEqual(self.status("post", "auth/change-password/", same), 400)
        response = self.client.post("/api/auth/change-password/", {"current_password": NEW, "new_password": PASSWORD})
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {response.data['token']}")
        self.assertEqual(self.status("get", "properties/"), 200)

    def test_only_granted_pages_are_reachable(self):
        me = self.ready_member(["listings"])["user"]
        self.assertEqual(me["admin_pages"], ["listings"])
        self.assertEqual(self.status("get", "properties/?scope=review"), 200)
        for url in ("admin/users/", "admin/analytics/", "admin/activity/", "payments/", "projects/",
                    "offers/", "enquiries/", "commissions/", "threads/", "construction-requests/", "admin/team/"):
            self.assertEqual(self.status("get", url), 403, url)
        self.assertEqual(self.client.get("/api/dashboard/").data["stats"], [])

    def test_member_cannot_escalate(self):
        self.ready_member(["users"])
        self.assertEqual(self.status("post", "admin/team/", {}), 403)
        self.assertEqual(self.status("post", f"admin/users/{self.admin.pk}/suspend/"), 403)
        self.assertEqual(self.status("patch", f"admin/users/{self.admin.pk}/", {"is_active": False}), 403)
        self.client.patch(f"/api/admin/users/{self.buyer.pk}/", {"role": "admin"}, format="json")
        self.buyer.refresh_from_db()
        self.assertEqual(self.buyer.role, "buyer")

    def test_super_admin_edits_resets_and_deactivates(self):
        member = self.create(["payments"])
        url = f"admin/team/{member['id']}/"
        self.assertEqual(self.api(self.admin, "patch", url, {"pages": ["sales"]}, 200)["admin_pages"], ["sales"])
        self.api(self.admin, "patch", url, {"pages": []}, 400)
        self.api(self.admin, "post", url + "reset_password/", {"password": "123"}, 400)
        self.api(self.admin, "post", url + "reset_password/", {"password": PASSWORD}, 200)
        self.login(password=NEW, expect=400)
        self.api(self.admin, "post", url + "set_active/", {"active": False}, 200)
        self.login(password=PASSWORD, expect=400)
        self.api(self.admin, "post", f"admin/team/{self.admin.pk}/set_active/", {"active": False}, 400)

    def test_validation(self):
        self.create(pages=[], expect=400)
        self.create(pages=["nope"], expect=400)
        self.create(password="short", expect=400)
        self.create(email=self.buyer.email, expect=400)
        self.api(self.buyer, "get", "admin/team/", expect=403)
