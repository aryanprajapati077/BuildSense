"""
Load demo data for all six roles.

Records are created through the real API so notifications, activity logs and
status changes are exactly what a live user would produce.

    python manage.py seed_demo
"""

from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files import File
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.demo_history import seed_history
from apps.construction.models import ProgressUpdate
from apps.properties.models import Property, PropertyImage

User = get_user_model()
PASSWORD = "BuildSense@123"
PHOTOS = Path(__file__).resolve().parents[2] / "demo_photos"

# Cover first, then gallery shots, in the same order as PROPERTIES.
PROPERTY_PHOTOS = [
    ["villa", "living", "kitchen"],
    ["apartment", "living", "kitchen"],
    ["plot"],
    ["rowhouse", "living", "kitchen"],
    ["seaview", "seaview-skyline", "living"],
    ["office", "office-interior"],
]

USERS = [
    ("admin", "admin", "Aditi", "Rao", "Pune", {}),
    ("buyer", "buyer", "Rahul", "Sharma", "Pune", {"phone": "+91 90000 00001"}),
    ("buyer2", "buyer", "Meera", "Iyer", "Mumbai", {"phone": "+91 90000 00002"}),
    ("seller", "seller", "Sanjay", "Patil", "Pune", {"phone": "+91 90000 00003"}),
    ("broker", "broker", "Neha", "Kulkarni", "Pune", {
        "company_name": "Keystone Realty", "years_experience": 8, "specialization": "Residential resale",
        "license_number": "DEMO-BRK-001", "phone": "+91 90000 00004"}),
    ("architect", "architect", "Arjun", "Mehta", "Pune", {
        "company_name": "Studio Mehta", "years_experience": 11, "specialization": "Climate-responsive homes",
        "license_number": "DEMO-ARC-001", "phone": "+91 90000 00005"}),
    ("builder", "construction", "Vikram", "Singh", "Pune", {
        "company_name": "Deccan Buildworks", "years_experience": 15, "specialization": "Turnkey villas",
        "license_number": "DEMO-CON-001", "phone": "+91 90000 00006"}),
    ("builder2", "construction", "Farah", "Khan", "Mumbai", {
        "company_name": "Harbour Constructions", "years_experience": 9, "specialization": "Low-rise residential",
        "license_number": "DEMO-CON-002", "phone": "+91 90000 00007"}),
]

PROPERTIES = [
    ("Garden Villa in Baner", "villa", 18500000, 2800, 4, 4, "Baner", "Pune", True,
     ["Private garden", "Covered parking", "Solar water heater", "24x7 security"]),
    ("2 BHK near Hinjawadi IT Park", "apartment", 7200000, 1050, 2, 2, "Hinjawadi", "Pune", True,
     ["Lift", "Gym", "Power backup"]),
    ("East-facing residential plot", "plot", 5400000, 2000, 0, 0, "Wagholi", "Pune", True,
     ["Clear title", "Compound wall", "Road access"]),
    ("Row house in Kothrud", "house", 14500000, 1900, 3, 3, "Kothrud", "Pune", False,
     ["Terrace", "Modular kitchen"]),
    ("Sea-view apartment", "apartment", 32500000, 1450, 3, 3, "Bandra West", "Mumbai", False,
     ["Sea view", "Concierge", "Two car parks"]),
    ("Street-front office space", "commercial", 12800000, 900, 0, 2, "Viman Nagar", "Pune", False,
     ["Glass frontage", "Fire safety", "Parking"]),
]


class Command(BaseCommand):
    help = "Seed demo users and a connected workflow for every role."

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true", help="Allow seeding when DEBUG is off.")

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG and not options["force"]:
            raise CommandError("Refusing to create demo accounts with known passwords while DEBUG is off.")
        if User.objects.filter(email="buyer@buildsense.demo").exists():
            self.stdout.write("Demo data already present — nothing to do.")
            return

        users = {}
        for key, role, first, last, city, extra in USERS:
            users[key] = User.objects.create_user(
                email=f"{key}@buildsense.demo", password=PASSWORD, role=role, first_name=first, last_name=last,
                city=city, state="Maharashtra", is_verified=True, verification_status="verified",
                verified_at=timezone.now(), is_superuser=(role == "admin"), **extra)
        # One professional left unverified so the admin has something to review.
        User.objects.create_user(
            email="newarchitect@buildsense.demo", password=PASSWORD, role="architect", first_name="Kabir",
            last_name="Das", city="Nashik", license_number="DEMO-ARC-002", specialization="Interiors")

        client = APIClient(HTTP_HOST=(settings.ALLOWED_HOSTS or ["localhost"])[0].lstrip(".").replace("*", "localhost"))

        def call(who, url, data=None, method="post"):
            client.force_authenticate(users[who])
            response = getattr(client, method)(f"/api/{url}", data or {}, format="json", secure=not settings.DEBUG)
            if response.status_code >= 300:
                raise CommandError(f"{who} {method} {url} -> {response.status_code}: {getattr(response, 'data', '')}")
            return response.data

        today = timezone.localdate()
        in_days = lambda d, h=11: (timezone.localtime() + timedelta(days=d)).replace(  # noqa: E731
            hour=h, minute=0, second=0, microsecond=0).isoformat()

        # ---- listings ---------------------------------------------------
        props = []
        for i, (title, ptype, price, area, beds, baths, locality, city, brokered, amenities) in enumerate(PROPERTIES):
            props.append(call("seller", "properties/", {
                "title": title, "property_type": ptype, "price": str(price), "area_sqft": area, "bedrooms": beds,
                "bathrooms": baths, "locality": locality, "city": city, "state": "Maharashtra",
                "address": f"{12 + i * 7}, {locality} Main Road", "amenities": amenities,
                "description": f"{title} in {locality}, {city}. Well connected to schools, hospitals and transit. "
                               "Documents are available for verification during a site visit.",
                **({"broker_id": users["broker"].pk} if brokered else {}),
            })["id"])
        for pid in props[:5]:  # the last listing stays pending for admin review
            call("admin", f"properties/{pid}/approve/")
        call("admin", f"properties/{props[0]}/feature/")

        # ---- buying journey ---------------------------------------------
        call("buyer", f"properties/{props[0]}/save/")
        call("buyer", f"properties/{props[2]}/save/")
        enquiry = call("buyer", "enquiries/", {"property": props[0], "message": "Is the price negotiable?"})
        call("broker", f"enquiries/{enquiry['id']}/respond/", {"response": "Slightly — let's discuss after a visit."})
        visit = call("buyer", "visits/", {"property": props[0], "scheduled_at": in_days(4)})
        call("broker", f"visits/{visit['id']}/confirm/", {"note": "Meet at the main gate."})
        call("buyer2", "enquiries/", {"property": props[1], "message": "What are the monthly maintenance charges?"})
        call("broker", "referrals/", {"buyer_id": users["buyer"].pk, "property": props[2],
                                      "note": "If you decide to build instead, this plot is a good fit."})

        # A completed sale, so commissions and earnings are populated.
        offer = call("buyer2", "offers/", {"property": props[1], "amount": "7000000", "message": "Ready to close."})
        call("seller", f"offers/{offer['id']}/accept/")
        pay = call("buyer2", "payments/", {"offer": offer["id"], "title": "Booking amount", "amount": "700000",
                                           "method": "bank_transfer", "reference": "DEMO-TXN-1001"})
        call("seller", f"payments/{pay['id']}/confirm/")
        call("seller", f"offers/{offer['id']}/complete/")

        # ---- construction journey ---------------------------------------
        design_body = lambda rid, title, fee: {  # noqa: E731
            "request": rid, "title": title, "design_fee": fee, "floors": 2, "built_up_area_sqft": 2200,
            "room_layout": "Ground: living, dining, kitchen, 1 bedroom, utility.\nFirst: 2 bedrooms, study, terrace.",
            "technical_notes": "Isolated footings with plinth beam. Cross-ventilation on the east–west axis.",
            "materials": [
                {"category": "cement", "item": "OPC 53 grade cement", "quantity": "850", "unit": "bag", "unit_rate": "420"},
                {"category": "steel", "item": "Fe550 TMT bars", "quantity": "8.5", "unit": "tonne", "unit_rate": "62000"},
                {"category": "bricks", "item": "AAC blocks", "quantity": "7200", "unit": "nos", "unit_rate": "65"},
                {"category": "sand", "item": "M-sand", "quantity": "2400", "unit": "cu.ft", "unit_rate": "60"},
                {"category": "finishing", "item": "Vitrified tiles", "quantity": "2200", "unit": "sq.ft", "unit_rate": "85"},
            ],
        }

        def build_request(title, city, **extra):
            return call("buyer", "construction-requests/", {
                "title": title, "city": city, "state": "Maharashtra", "plot_area_sqft": 2000, "floors": 2,
                "bedrooms": 3, "bathrooms": 3, "budget_min": "4000000", "budget_max": "6000000",
                "requirements": "Natural light, a home office and a small garden. Vastu-friendly entrance preferred.",
                "preferred_start_date": str(today + timedelta(days=20)), "architect_id": users["architect"].pk,
                "company_ids": [users["builder"].pk, users["builder2"].pk], **extra,
            })["id"]

        # Project already under construction
        r1 = build_request("Sharma family home", "Pune", needs_plot=True, plot=props[2])
        call("architect", f"construction-requests/{r1}/respond_architect/", {"accept": True})
        d1 = call("architect", "designs/", design_body(r1, "Courtyard house", "95000"))
        call("buyer", f"designs/{d1['id']}/approve/")
        quote = lambda who, rid, did, m, l, w: call(who, "quotations/", {  # noqa: E731
            "request": rid, "design": did, "material_cost": m, "labour_cost": l, "other_cost": "250000",
            "duration_weeks": w, "scope": "Turnkey construction including structure, MEP and finishing.",
            "payment_terms": "10% advance, then stage-wise milestones.",
            "valid_until": str(today + timedelta(days=45))})
        q1 = quote("builder", r1, d1["id"], "3100000", "1650000", 42)
        quote("builder2", r1, d1["id"], "3300000", "1800000", 38)
        project = call("buyer", f"quotations/{q1['id']}/accept/")["project_id"]
        fee = call("architect", "payments/", method="get")["results"][0]
        call("buyer", f"payments/{fee['id']}/pay/", {"method": "upi", "reference": "DEMO-TXN-1002"})
        call("architect", f"payments/{fee['id']}/confirm/")

        call("builder", f"projects/{project}/updates/", {"stage": "site_prep", "progress_percent": 8,
                                                         "note": "Site cleared, boundary marked and soil test done."})
        call("builder", f"projects/{project}/updates/", {"stage": "foundation", "progress_percent": 24,
                                                         "note": "Footings and plinth beam completed."})
        call("architect", f"projects/{project}/updates/", {"note": "Cure the plinth for 10 days before backfilling."})
        for category, desc, amount, ago in [
            ("permits", "Plan approval and fees", "85000", 40), ("materials", "Cement and steel — first lot", "620000", 25),
            ("labour", "Excavation and foundation crew", "240000", 12), ("equipment", "Mixer and vibrator hire", "42000", 8),
        ]:
            call("builder", "expenses/", {"project": project, "category": category, "description": desc,
                                          "amount": amount, "date": str(today - timedelta(days=ago))})
        advance = call("builder", "payments/", {"project": project, "title": "Mobilisation advance", "amount": "500000"})
        call("buyer", f"payments/{advance['id']}/pay/", {"method": "bank_transfer", "reference": "DEMO-TXN-1003"})
        call("builder", f"payments/{advance['id']}/confirm/")
        call("builder", "payments/", {"project": project, "title": "Foundation milestone", "amount": "750000",
                                      "due_date": str(today + timedelta(days=7))})

        # Request at the quotation stage
        r2 = build_request("Weekend cottage, Lonavala", "Lonavala")
        call("architect", f"construction-requests/{r2}/respond_architect/", {"accept": True})
        d2 = call("architect", "designs/", design_body(r2, "Hillside cottage", "60000"))
        call("buyer", f"designs/{d2['id']}/approve/")
        quote("builder", r2, d2["id"], "2600000", "1300000", 30)

        # Fresh request awaiting the architect
        build_request("Parents' ground-floor home", "Nashik")

        call("buyer", "threads/", {"recipient_id": users["builder"].pk, "subject": "Site visit this week",
                                   "body": "Can we walk through the foundation work on Saturday?"})

        self._attach_photos(props, project)
        seed_history(users)

        self.stdout.write(self.style.SUCCESS("Demo data created. Password for every account: " + PASSWORD))
        for key, role, *_ in USERS:
            self.stdout.write(f"  {role:<13} {key}@buildsense.demo")

    def _attach_photos(self, property_ids, project_id):
        def photo(name):
            path = PHOTOS / f"{name}.jpg"
            return path if path.exists() else None

        for pid, names in zip(property_ids, PROPERTY_PHOTOS):
            prop = Property.objects.get(pk=pid)
            for index, name in enumerate(names):
                path = photo(name)
                if not path:
                    continue
                with path.open("rb") as handle:
                    image = PropertyImage(property=prop, caption="Representative demo photo")
                    image.image.save(path.name, File(handle), save=True)
                if index == 0:
                    prop.cover_image = image.image.name
                    prop.save(update_fields=["cover_image"])

        path = photo("construction")
        update = ProgressUpdate.objects.filter(project_id=project_id, stage="foundation").last()
        if path and update:
            with path.open("rb") as handle:
                update.photo.save(path.name, File(handle), save=True)
