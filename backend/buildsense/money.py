from decimal import ROUND_HALF_UP, Decimal


def inr(amount):
    """Format rupees with Indian digit grouping: 4150000 -> ₹41,50,000."""
    value = Decimal(amount).quantize(Decimal("1"), ROUND_HALF_UP)
    sign, digits = ("-" if value < 0 else ""), str(abs(value))
    head, tail = digits[:-3], digits[-3:]
    groups = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return f"{sign}₹{','.join([*groups, tail])}"
