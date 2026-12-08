"""The two end-to-end journeys from the BuildSense requirements document."""

from decimal import Decimal

from apps.communication.models import Notification

from .base import BaseCase


class BuyExistingHouseTests(BaseCase):
    def test_full_purchase_journey(self):
        # 1. Seller adds a property and picks a broker
        prop = self.api(self.seller, "post", "properties/", self.listing_payload(broker_id=self.broker.pk), 201)
        self.assertEqual(prop["status"], "pending")
        pid = prop["id"]
        self.assertEqual(self.api(None, "get", "properties/", expect=200)["count"], 0)

        # 6. Admin approves the listing
        self.api(self.seller, "post", f"properties/{pid}/approve/", expect=403)
        self.api(self.admin, "post", f"properties/{pid}/approve/", expect=200)

        # 3. Buyer searches and views
        found = self.api(None, "get", "properties/?city=pune&max_price=12000000&bedrooms=3", expect=200)
        self.assertEqual(found["count"], 1)
        self.api(self.buyer, "post", f"properties/{pid}/save/", expect=200)
        self.assertTrue(self.api(self.buyer, "get", f"properties/{pid}/", expect=200)["is_saved"])

        # 4. Buyer contacts the broker and books a visit
        enquiry = self.api(self.buyer, "post", "enquiries/", {"property": pid, "message": "Still available?"}, 201)
        self.assertEqual(enquiry["assigned_to"]["id"], self.broker.pk)
        self.api(self.broker, "post", f"enquiries/{enquiry['id']}/respond/", {"response": "Yes it is"}, 200)
        visit = self.api(self.buyer, "post", "visits/", {"property": pid, "scheduled_at": self.future()}, 201)
        self.api(self.buyer, "post", f"visits/{visit['id']}/confirm/", expect=403)
        self.api(self.broker, "post", f"visits/{visit['id']}/confirm/", expect=200)
        self.api(self.broker, "post", f"visits/{visit['id']}/complete/", expect=200)
        self.api(self.buyer, "post", f"visits/{visit['id']}/feedback/", {"rating": 5, "feedback": "Loved it"}, 200)

        # 5. Buyer proceeds with the purchase
        offer = self.api(self.buyer, "post", "offers/", {"property": pid, "amount": "9500000"}, 201)
        rival = self.api(self.buyer2, "post", "offers/", {"property": pid, "amount": "9000000"}, 201)
        self.api(self.buyer, "post", f"offers/{offer['id']}/accept/", expect=403)
        self.api(self.seller, "post", f"offers/{offer['id']}/accept/", expect=200)
        self.assertEqual(self.api(self.buyer2, "get", f"offers/{rival['id']}/", expect=200)["status"], "rejected")

        payment = self.api(self.buyer, "post", "payments/", {
            "offer": offer["id"], "title": "Token amount", "amount": "500000", "method": "upi"}, 201)
        self.assertEqual(payment["status"], "paid")
        self.api(self.buyer, "post", f"payments/{payment['id']}/confirm/", expect=403)
        self.api(self.seller, "post", f"payments/{payment['id']}/confirm/", expect=200)
        self.api(self.buyer, "post", "payments/", {
            "offer": offer["id"], "title": "Too much", "amount": "9500000", "method": "upi"}, 400)

        done = self.api(self.seller, "post", f"offers/{offer['id']}/complete/", expect=200)
        self.assertEqual(done["status"], "completed")
        self.assertEqual(Decimal(done["amount_paid"]), Decimal("500000"))

        commissions = self.api(self.broker, "get", "commissions/", expect=200)
        self.assertEqual(commissions["count"], 1)
        self.assertEqual(Decimal(commissions["results"][0]["amount"]), Decimal("190000.00"))
        self.api(self.seller, "post", f"commissions/{commissions['results'][0]['id']}/mark_paid/", expect=200)
        self.assertTrue(Notification.objects.filter(user=self.broker, title="Commission paid").exists())


class BuildNewHouseTests(BaseCase):
    def test_full_construction_journey(self):
        # Seller's plot (step 4)
        plot = self.api(self.seller, "post", "properties/", self.listing_payload(
            title="Corner plot", property_type="plot", bedrooms=0, bathrooms=0), 201)
        self.api(self.admin, "post", f"properties/{plot['id']}/approve/", expect=200)

        # 1. Buyer submits a request
        req = self.api(self.buyer, "post", "construction-requests/", self.request_payload(
            architect_id=self.architect.pk, company_ids=[self.company.pk, self.company2.pk],
            needs_plot=True, plot=plot["id"]), 201)
        rid = req["id"]

        # 2. Architect designs
        design_body = {
            "request": rid, "title": "Courtyard home", "design_fee": "75000", "floors": 2,
            "materials": [
                {"category": "cement", "item": "OPC 53", "quantity": "400", "unit": "bag", "unit_rate": "420"},
                {"category": "steel", "item": "TMT bars", "quantity": "3.5", "unit": "tonne", "unit_rate": "62000"},
            ],
        }
        self.api(self.architect, "post", "designs/", design_body, 400)  # must accept first
        self.api(self.architect, "post", f"construction-requests/{rid}/respond_architect/", {"accept": True}, 200)
        v1 = self.api(self.architect, "post", "designs/", design_body, 201)
        self.assertEqual(Decimal(v1["estimated_material_cost"]), Decimal("385000.00"))
        self.assertEqual(self.api(self.company, "get", "designs/", expect=200)["count"], 0)
        self.api(self.buyer, "post", f"designs/{v1['id']}/request_revision/", {"feedback": "Bigger kitchen"}, 200)
        v2 = self.api(self.architect, "post", "designs/", design_body, 201)
        self.assertEqual(v2["version"], 2)
        self.api(self.buyer, "post", f"designs/{v2['id']}/approve/", expect=200)
        self.assertEqual(self.api(self.company, "get", "designs/", expect=200)["count"], 1)

        fee = self.api(self.architect, "get", "payments/", expect=200)["results"][0]
        self.assertEqual(fee["purpose"], "design_fee")
        self.api(self.buyer, "post", f"payments/{fee['id']}/pay/", {"method": "bank_transfer"}, 200)
        self.api(self.architect, "post", f"payments/{fee['id']}/confirm/", expect=200)

        # 3. Companies quote; buyer approves one
        quote = lambda labour: {"request": rid, "design": v2["id"], "material_cost": "2200000",  # noqa: E731
                                "labour_cost": labour, "duration_weeks": 40, "scope": "Turnkey"}
        q1 = self.api(self.company, "post", "quotations/", quote("1300000"), 201)
        q2 = self.api(self.company2, "post", "quotations/", quote("1600000"), 201)
        self.api(self.company, "post", "quotations/", quote("1"), 400)  # one open quote per company
        self.assertEqual(self.api(self.company, "get", "quotations/", expect=200)["count"], 1)
        self.assertEqual(self.api(self.buyer, "get", f"quotations/?request={rid}", expect=200)["count"], 2)
        self.api(self.company, "post", f"quotations/{q1['id']}/accept/", expect=403)
        accepted = self.api(self.buyer, "post", f"quotations/{q1['id']}/accept/", expect=200)
        project_id = accepted["project_id"]
        self.assertEqual(self.api(self.company2, "get", f"quotations/{q2['id']}/", expect=200)["status"], "rejected")

        # Construction: progress, expenses, milestone payments
        self.api(self.company, "post", f"projects/{project_id}/updates/", {
            "stage": "foundation", "progress_percent": 20, "note": "Footings poured"}, 201)
        arch_note = self.api(self.architect, "post", f"projects/{project_id}/updates/", {
            "progress_percent": 99, "note": "Cure for 14 days"}, 201)
        self.assertEqual(arch_note["progress_percent"], 20)  # architects cannot move progress
        self.api(self.company, "post", "expenses/", {
            "project": project_id, "category": "materials", "description": "Cement", "amount": "180000",
            "date": "2026-01-10"}, 201)

        as_company = self.api(self.company, "get", f"projects/{project_id}/", expect=200)
        self.assertEqual(as_company["status"], "in_progress")
        self.assertEqual(Decimal(as_company["total_expenses"]), Decimal("180000"))
        as_buyer = self.api(self.buyer, "get", f"projects/{project_id}/", expect=200)
        self.assertIsNone(as_buyer["total_expenses"])
        self.assertEqual(Decimal(as_buyer["budget"]), Decimal("3500000"))
        self.assertIsNone(self.api(self.architect, "get", f"projects/{project_id}/", expect=200)["budget"])
        self.assertEqual(self.api(self.buyer, "get", "expenses/", expect=200)["count"], 0)

        milestone = self.api(self.company, "post", "payments/", {
            "project": project_id, "title": "Foundation milestone", "amount": "700000"}, 201)
        self.assertEqual(milestone["status"], "requested")
        self.api(self.buyer, "post", f"payments/{milestone['id']}/pay/", {"method": "cheque"}, 200)
        self.api(self.company, "post", f"payments/{milestone['id']}/dispute/", expect=200)
        self.api(self.buyer, "post", f"payments/{milestone['id']}/pay/", {"method": "upi"}, 200)
        self.api(self.company, "post", f"payments/{milestone['id']}/confirm/", expect=200)

        self.api(self.company, "patch", f"projects/{project_id}/", {"budget": "1"}, 400)
        self.api(self.buyer, "patch", f"projects/{project_id}/", {"status": "completed"}, 403)
        done = self.api(self.company, "patch", f"projects/{project_id}/", {"status": "completed"}, 200)
        self.assertEqual(done["progress_percent"], 100)
        self.api(self.company, "patch", f"projects/{project_id}/", {"status": "in_progress"}, 400)
