from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APITestCase

User = get_user_model()
PASSWORD = "Str0ng!Passw0rd"


class BaseCase(APITestCase):
    def setUp(self):
        cache.clear()  # reset throttling between tests

    @classmethod
    def make(cls, role, name, verified=True, **extra):
        return User.objects.create_user(
            email=f"{name}@test.dev", password=PASSWORD, role=role, first_name=name.title(),
            is_verified=verified, **extra)

    @classmethod
    def setUpTestData(cls):
        cls.buyer = cls.make("buyer", "buyer")
        cls.buyer2 = cls.make("buyer", "otherbuyer")
        cls.seller = cls.make("seller", "seller")
        cls.broker = cls.make("broker", "broker")
        cls.architect = cls.make("architect", "architect")
        cls.company = cls.make("construction", "company", company_name="Alpha Builders")
        cls.company2 = cls.make("construction", "rival", company_name="Beta Builders")
        cls.admin = cls.make("admin", "boss", is_super_admin=True)

    def api(self, user, method, url, data=None, expect=None, fmt="json"):
        if user:
            self.client.force_authenticate(user)
        else:
            self.client.force_authenticate(None)
        response = getattr(self.client, method)(f"/api/{url}", data, format=fmt)
        if expect is not None:
            self.assertEqual(response.status_code, expect, getattr(response, "data", response))
        return response.data if hasattr(response, "data") else response

    def listing_payload(self, **extra):
        return {
            "title": "Sunrise Villa", "description": "Bright corner villa", "property_type": "villa",
            "price": "10000000", "area_sqft": 2400, "bedrooms": 4, "bathrooms": 3, "address": "12 Palm Street",
            "city": "Pune", "state": "Maharashtra", **extra,
        }

    def future(self, days=3):
        return (timezone.now() + timedelta(days=days)).isoformat()

    def request_payload(self, **extra):
        return {
            "title": "Family home", "requirements": "3BHK with garden", "city": "Pune", "plot_area_sqft": 1800,
            "floors": 2, "bedrooms": 3, "bathrooms": 3, "budget_min": "3000000", "budget_max": "4500000", **extra,
        }
