"""
Backdated demo records so the admin charts have a year of history to show.

Everything here is fictional sample data, created only by `seed_demo`.
"""

import random
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.utils import timezone

from apps.construction.models import ConstructionRequest, Design, Project, Quotation
from apps.payments.models import Payment
from apps.properties.models import Commission, Enquiry, Offer, Property, SiteVisit

User = get_user_model()
FIRST = ["Aarav", "Diya", "Ishaan", "Ananya", "Rohan", "Sneha", "Kunal", "Priya", "Nikhil", "Tara", "Dev", "Isha"]
LAST = ["Joshi", "Nair", "Desai", "Bose", "Reddy", "Shah", "Pillai", "Verma", "Gokhale", "Menon"]
PLACES = [("Baner", "Pune"), ("Wakad", "Pune"), ("Aundh", "Pune"), ("Powai", "Mumbai"), ("Thane West", "Mumbai"),
          ("Gangapur Road", "Nashik"), ("Khandala", "Lonavala")]


def stamp(model, pk, **fields):
    model.objects.filter(pk=pk).update(**fields)  # update() bypasses auto_now_add


def seed_history(users):
    rng = random.Random(2026)
    now = timezone.now()

    def ago(months, spread=24):
        return now - timedelta(days=months * 30 + rng.randint(1, spread))

    counter = 0

    def person(role, when):
        nonlocal counter
        counter += 1
        user = User(email=f"history{counter}@buildsense.demo", role=role, first_name=rng.choice(FIRST),
                    last_name=rng.choice(LAST), city=rng.choice(PLACES)[1], is_verified=True,
                    verification_status="verified", date_joined=when)
        user.set_unusable_password()
        user.save()
        return user

    buyers, sellers = [], []
    for months in range(11, 0, -1):
        growth = 12 - months
        for _ in range(1 + growth // 3 + rng.randint(0, 1)):
            buyers.append((person("buyer", ago(months)), months))
        for _ in range(rng.randint(0, 1) + (1 if months % 3 == 0 else 0)):
            sellers.append(person("seller", ago(months)))
    sellers = sellers or [users["seller"]]

    # Past property deals: some enquiries stall at each step so the funnel is realistic.
    for months in range(11, 0, -1):
        for n in range(rng.randint(2, 4)):
            locality, city = rng.choice(PLACES)
            price = Decimal(rng.randrange(45, 160)) * 100000
            seller = rng.choice(sellers)
            broker = users["broker"] if rng.random() < 0.6 else None
            listed = ago(months)
            prop = Property.objects.create(
                seller=seller, broker=broker, created_by=seller, title=f"{rng.choice([2, 3])} BHK in {locality}",
                description="Historical demo listing.", property_type=rng.choice(["apartment", "house", "villa"]),
                price=price, area_sqft=rng.randrange(850, 2400, 50), bedrooms=3, bathrooms=2,
                address=f"{rng.randint(1, 90)} {locality}", locality=locality, city=city, state="Maharashtra",
                status=Property.Status.ARCHIVED)
            stamp(Property, prop.pk, created_at=listed)
            buyer = rng.choice([b for b, m in buyers if m >= months] or [users["buyer"]])
            enquiry = Enquiry.objects.create(property=prop, buyer=buyer, assigned_to=broker or seller,
                                             message="Interested.", status=Enquiry.Status.CLOSED)
            stamp(Enquiry, enquiry.pk, created_at=listed + timedelta(days=2))
            reach = rng.random()
            if reach < 0.25:
                continue
            visit = SiteVisit.objects.create(property=prop, buyer=buyer, host=broker or seller,
                                             scheduled_at=listed + timedelta(days=5), status="completed")
            stamp(SiteVisit, visit.pk, created_at=listed + timedelta(days=3))
            if reach < 0.45:
                continue
            closed = min(listed + timedelta(days=rng.randint(8, 20)), now - timedelta(days=1))
            sold = reach >= 0.6
            offer = Offer.objects.create(property=prop, buyer=buyer, amount=price,
                                         status="completed" if sold else "rejected",
                                         completed_at=closed if sold else None, responded_at=closed)
            stamp(Offer, offer.pk, created_at=listed + timedelta(days=6))
            if not sold:
                continue
            stamp(Property, prop.pk, status=Property.Status.SOLD)
            payment = Payment.objects.create(
                offer=offer, payer=buyer, payee=seller, created_by=buyer, title="Booking amount",
                purpose="property", amount=(price * Decimal("0.10")).quantize(Decimal("1")), status="confirmed",
                method="bank_transfer", paid_at=closed, confirmed_at=closed)
            stamp(Payment, payment.pk, created_at=closed)
            if broker:
                commission = Commission.objects.create(
                    broker=broker, offer=offer, property=prop, sale_amount=price, rate=Decimal("2.00"),
                    amount=price * Decimal("0.02"), status="paid", paid_at=closed)
                stamp(Commission, commission.pk, created_at=closed)

    # Past construction work with milestone payments.
    builders = [users["builder"], users["builder2"]]
    for index, months in enumerate((10, 8, 7, 5, 4, 3, 2, 1)):
        buyer = rng.choice([b for b, m in buyers if m >= months] or [users["buyer2"]])
        locality, city = rng.choice(PLACES)
        raised = ago(months, 15)
        req = ConstructionRequest.objects.create(
            buyer=buyer, title=f"Home at {locality}", requirements="Historical demo request.", city=city,
            plot_area_sqft=1800, budget_min=3000000, budget_max=5000000, architect=users["architect"],
            architect_status="accepted")
        stamp(ConstructionRequest, req.pk, created_at=raised)
        builder = builders[index % 2]
        req.companies.add(builder)
        if index in (1, 4):
            continue  # stalled before design
        design = Design.objects.create(request=req, architect=users["architect"], title="Concept", status="approved")
        stamp(Design, design.pk, created_at=raised + timedelta(days=6))
        quote = Quotation.objects.create(
            request=req, company=builder, design=design, material_cost=2400000, labour_cost=1200000,
            duration_weeks=30, scope="Turnkey", status="submitted" if index == 6 else "accepted")
        stamp(Quotation, quote.pk, created_at=raised + timedelta(days=10))
        if index == 6:
            stamp(ConstructionRequest, req.pk, status="quoted")
            continue
        done = months >= 5
        project = Project.objects.create(
            request=req, quotation=quote, buyer=buyer, company=builder, architect=users["architect"],
            name=req.title, city=city, budget=quote.total_amount, status="completed" if done else "in_progress",
            stage="handover" if done else "structure", progress_percent=100 if done else 45,
            start_date=(raised + timedelta(days=20)).date())
        stamp(Project, project.pk, created_at=raised + timedelta(days=14))
        stamp(ConstructionRequest, req.pk, status="contracted")
        for m in range(months - 1, max(months - 4, -1), -1):
            when = min(raised + timedelta(days=30 * (months - m)), now - timedelta(days=1))
            payment = Payment.objects.create(
                project=project, payer=buyer, payee=builder, created_by=builder, title="Stage milestone",
                purpose="milestone", amount=rng.randrange(5, 9) * 100000, status="confirmed", method="upi",
                paid_at=when, confirmed_at=when)
            stamp(Payment, payment.pk, created_at=when)

    # The named demo accounts joined at the start of the window.
    User.objects.filter(pk__in=[u.pk for u in users.values()]).update(date_joined=now - timedelta(days=335))
