import django_filters

from .models import Property


class PropertyFilter(django_filters.FilterSet):
    city = django_filters.CharFilter(lookup_expr="icontains")
    locality = django_filters.CharFilter(lookup_expr="icontains")
    min_price = django_filters.NumberFilter(field_name="price", lookup_expr="gte")
    max_price = django_filters.NumberFilter(field_name="price", lookup_expr="lte")
    min_area = django_filters.NumberFilter(field_name="area_sqft", lookup_expr="gte")
    max_area = django_filters.NumberFilter(field_name="area_sqft", lookup_expr="lte")
    bedrooms = django_filters.NumberFilter(field_name="bedrooms", lookup_expr="gte")
    property_type = django_filters.MultipleChoiceFilter(choices=Property.Type.choices)
    status = django_filters.MultipleChoiceFilter(choices=Property.Status.choices)

    class Meta:
        model = Property
        fields = ["city", "locality", "property_type", "status", "seller", "broker", "is_featured"]
