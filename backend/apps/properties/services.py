from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.utils import timezone

from apps.communication.services import log_activity, notify
from buildsense.money import inr

from .models import Commission, Enquiry, Offer, Property


@transaction.atomic
def complete_sale(offer, actor):
    """Mark an accepted offer as completed, the property as sold and raise the broker's commission."""
    offer = Offer.objects.select_for_update().select_related("property").get(pk=offer.pk)
    if offer.status == Offer.Status.COMPLETED:
        return offer
    if offer.status != Offer.Status.ACCEPTED:
        raise ValueError("Only an accepted offer can be completed.")

    prop = offer.property
    offer.status = Offer.Status.COMPLETED
    offer.completed_at = timezone.now()
    offer.save(update_fields=["status", "completed_at", "updated_at"])

    prop.status = Property.Status.SOLD
    prop.save(update_fields=["status", "updated_at"])

    Enquiry.objects.filter(property=prop).exclude(status=Enquiry.Status.CLOSED).update(status=Enquiry.Status.CLOSED)

    if prop.broker_id:
        amount = (offer.amount * prop.commission_rate / Decimal("100")).quantize(Decimal("0.01"), ROUND_HALF_UP)
        Commission.objects.get_or_create(
            offer=offer,
            defaults={"broker_id": prop.broker_id, "property": prop, "sale_amount": offer.amount,
                      "rate": prop.commission_rate, "amount": amount},
        )
        notify([prop.broker], "Commission earned", f"You earned a commission on {prop.title}.", kind="offer",
               link="/app/commissions")

    notify([offer.buyer, prop.seller], "Sale completed", f"The sale of {prop.title} is complete.", kind="offer",
           link="/app/offers")
    log_activity(actor, "property.sold", prop, f"{prop.title} sold for {inr(offer.amount)}")
    return offer
