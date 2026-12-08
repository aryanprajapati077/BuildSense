"""Section 6 of the spec: users only reach records they own or are authorised for."""

from django.core.files.uploadedfile import SimpleUploadedFile

from .base import PASSWORD, BaseCase, User


class AuthTests(BaseCase):
    def test_register_login_logout(self):
        body = {"email": "New@Test.dev", "password": PASSWORD, "first_name": "Nia", "role": "architect"}
        created = self.api(None, "post", "auth/register/", body, 201)
        self.assertEqual(created["user"]["email"], "new@test.dev")
        self.assertFalse(created["user"]["is_verified"])
        token = self.api(None, "post", "auth/login/", {"email": "new@test.dev", "password": PASSWORD}, 200)["token"]
        self.client.force_authenticate(None)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token}")
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 200)
        self.assertEqual(self.client.post("/api/auth/logout/").status_code, 204)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)

    def test_cannot_self_register_as_admin_or_with_weak_password(self):
        base = {"email": "x@test.dev", "password": PASSWORD, "first_name": "X", "role": "admin"}
        self.api(None, "post", "auth/register/", base, 400)
        self.api(None, "post", "auth/register/", {**base, "role": "buyer", "password": "12345678"}, 400)

    def test_profile_cannot_escalate(self):
        me = self.api(self.buyer, "patch", "auth/me/", {"role": "admin", "is_verified": False, "city": "Goa"}, 200)
        self.assertEqual((me["role"], me["city"]), ("buyer", "Goa"))

    def test_suspended_user_cannot_login(self):
        self.api(self.admin, "post", f"admin/users/{self.buyer.pk}/suspend/", expect=200)
        self.api(None, "post", "auth/login/", {"email": "buyer@test.dev", "password": PASSWORD}, 400)

    def test_anonymous_blocked(self):
        for url in ("enquiries/", "projects/", "payments/", "dashboard/", "admin/users/"):
            self.client.force_authenticate(None)
            self.assertEqual(self.client.get(f"/api/{url}").status_code, 401, url)


class IsolationTests(BaseCase):
    def test_construction_company_only_sees_requests_sent_to_it(self):
        req = self.api(self.buyer, "post", "construction-requests/",
                       self.request_payload(company_ids=[self.company.pk]), 201)
        self.assertEqual(self.api(self.company, "get", "construction-requests/")["count"], 1)
        self.assertEqual(self.api(self.company2, "get", "construction-requests/")["count"], 0)
        self.api(self.company2, "get", f"construction-requests/{req['id']}/", expect=404)
        self.api(self.company2, "post", "quotations/", {
            "request": req["id"], "material_cost": "1", "labour_cost": "1", "duration_weeks": 1, "scope": "x"}, 400)
        for outsider in (self.buyer2, self.seller, self.broker, self.architect):
            self.assertEqual(self.api(outsider, "get", "construction-requests/")["count"], 0)

    def test_unverified_providers_cannot_be_invited_or_listed(self):
        shady = self.make("construction", "shady", verified=False, company_name="Shady")
        self.api(self.buyer, "post", "construction-requests/", self.request_payload(company_ids=[shady.pk]), 400)
        names = [u["id"] for u in self.api(None, "get", "directory/?role=construction")["results"]]
        self.assertNotIn(shady.pk, names)
        self.api(self.admin, "post", f"admin/users/{shady.pk}/verify/", expect=200)
        self.api(self.buyer, "post", "construction-requests/", self.request_payload(company_ids=[shady.pk]), 201)

    def test_directory_hides_contact_details(self):
        row = self.api(None, "get", "directory/")["results"][0]
        self.assertNotIn("email", row)
        self.assertNotIn("phone", row)

    def test_enquiries_are_private(self):
        prop = self.api(self.seller, "post", "properties/", self.listing_payload(), 201)
        self.api(self.admin, "post", f"properties/{prop['id']}/approve/", expect=200)
        enquiry = self.api(self.buyer, "post", "enquiries/", {"property": prop["id"], "message": "Hi"}, 201)
        self.assertEqual(self.api(self.buyer2, "get", "enquiries/")["count"], 0)
        self.api(self.buyer2, "get", f"enquiries/{enquiry['id']}/", expect=404)
        self.api(self.buyer2, "get", f"threads/{enquiry['thread']}/messages/", expect=404)

    def test_pending_listing_hidden_and_not_editable_by_others(self):
        prop = self.api(self.seller, "post", "properties/", self.listing_payload(), 201)
        self.api(None, "get", f"properties/{prop['id']}/", expect=404)
        self.api(self.buyer, "get", f"properties/{prop['id']}/", expect=404)
        self.api(self.buyer, "post", "properties/", self.listing_payload(), 403)
        self.api(self.admin, "post", f"properties/{prop['id']}/approve/", expect=200)
        self.api(self.buyer, "patch", f"properties/{prop['id']}/", {"price": "1"}, 403)
        self.api(self.seller, "patch", f"properties/{prop['id']}/", {"status": "sold"}, 200)
        self.assertEqual(self.api(self.seller, "get", f"properties/{prop['id']}/")["status"], "approved")

    def test_broker_must_name_a_seller(self):
        self.api(self.broker, "post", "properties/", self.listing_payload(), 400)
        prop = self.api(self.broker, "post", "properties/", self.listing_payload(seller_id=self.seller.pk), 201)
        self.assertEqual(prop["broker"]["id"], self.broker.pk)

    def test_messaging_follows_role_matrix(self):
        body = {"subject": "Hello", "body": "Hi"}
        self.api(self.seller, "post", "threads/", {**body, "recipient_id": self.company.pk}, 400)
        self.api(self.broker, "post", "threads/", {**body, "recipient_id": self.architect.pk}, 400)
        thread = self.api(self.architect, "post", "threads/", {**body, "recipient_id": self.company.pk}, 201)
        self.api(self.company, "post", f"threads/{thread['id']}/messages/", {"body": "Got it"}, 201)
        self.api(self.buyer, "get", f"threads/{thread['id']}/", expect=404)

    def test_broker_referrals_require_a_connection(self):
        prop = self.api(self.seller, "post", "properties/", self.listing_payload(), 201)
        self.api(self.admin, "post", f"properties/{prop['id']}/approve/", expect=200)
        body = {"buyer_id": self.buyer.pk, "property": prop["id"], "note": "Great fit"}
        self.api(self.broker, "post", "referrals/", body, 400)
        self.api(self.buyer, "post", "threads/", {"recipient_id": self.broker.pk, "subject": "Help", "body": "Hi"}, 201)
        self.api(self.broker, "post", "referrals/", body, 201)
        self.assertEqual(self.api(self.buyer, "get", "referrals/")["count"], 1)
        self.assertEqual(self.api(self.buyer2, "get", "referrals/")["count"], 0)

    def test_notifications_are_per_user(self):
        self.api(self.buyer, "post", "construction-requests/",
                 self.request_payload(company_ids=[self.company.pk]), 201)
        self.assertEqual(self.api(self.company, "get", "notifications/unread_count/")["count"], 1)
        self.assertEqual(self.api(self.company2, "get", "notifications/unread_count/")["count"], 0)
        self.api(self.company, "post", "notifications/mark_all_read/", expect=200)
        self.assertEqual(self.api(self.company, "get", "notifications/unread_count/")["count"], 0)

    def test_dashboard_for_every_role(self):
        for user in (self.buyer, self.seller, self.broker, self.company, self.architect, self.admin):
            data = self.api(user, "get", "dashboard/", expect=200)
            self.assertEqual(data["role"], user.role)
            self.assertTrue(data["stats"])

    def test_admin_endpoints_restricted(self):
        self.api(self.buyer, "get", "admin/users/", expect=403)
        self.api(self.broker, "get", "admin/activity/", expect=403)
        self.assertGreaterEqual(self.api(self.admin, "get", "admin/users/")["count"], 8)

    def test_property_image_upload_validates_type(self):
        prop = self.api(self.seller, "post", "properties/", self.listing_payload(), 201)
        bad = SimpleUploadedFile("x.png", b"not an image", content_type="image/png")
        self.api(self.seller, "post", f"properties/{prop['id']}/images/", {"images": bad}, 400, fmt="multipart")

    def test_uploads_reject_html_disguised_as_files(self):
        gif = (b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xff\xff\xff!\xf9\x04\x00\x00\x00\x00\x00,"
               b"\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;")
        prop = self.api(self.seller, "post", "properties/", self.listing_payload(), 201)
        evil = SimpleUploadedFile("evil.html", gif + b"<script></script>", content_type="image/gif")
        self.api(self.seller, "post", f"properties/{prop['id']}/images/", {"images": evil}, 400, fmt="multipart")

        req = self.api(self.buyer, "post", "construction-requests/",
                       self.request_payload(company_ids=[self.company.pk]), 201)
        quote = self.api(self.company, "post", "quotations/", {
            "request": req["id"], "material_cost": "100", "labour_cost": "100", "duration_weeks": 4, "scope": "x"}, 201)
        project = self.api(self.buyer, "post", f"quotations/{quote['id']}/accept/", expect=200)["project_id"]
        receipt = SimpleUploadedFile("receipt.html", b"<script></script>", content_type="text/html")
        self.api(self.company, "post", "expenses/", {
            "project": project, "category": "other", "description": "x", "amount": "1", "date": "2026-01-01",
            "receipt": receipt}, 400, fmt="multipart")

    def test_analytics_is_admin_only_and_consistent(self):
        self.api(self.buyer, "get", "admin/analytics/", expect=403)
        data = self.api(self.admin, "get", "admin/analytics/?months=6", expect=200)
        self.assertEqual(len(data["months"]), 6)
        self.assertTrue(all(len(s) == 6 for s in data["series"].values()))
        self.assertEqual(sum(data["series"]["users"]), 8)
        for funnel in data["funnels"].values():
            values = [step["value"] for step in funnel]
            self.assertEqual(values, sorted(values, reverse=True))
