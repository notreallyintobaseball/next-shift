from datetime import date, datetime, time, timedelta

from django.db import transaction
from django.utils import timezone

from .models import Shift


def quarters_period(year, start_quarter, quarter_count):
    """Return the first date and the exclusive end date of the given quarters."""
    first_month = 3 * (start_quarter - 1) + 1
    end_month = first_month + 3 * quarter_count
    start = date(year, first_month, 1)
    end = date(year + (end_month - 1) // 12, (end_month - 1) % 12 + 1, 1)
    return start, end


def _midnight(day):
    return timezone.make_aware(datetime.combine(day, time.min))


@transaction.atomic
def generate_shifts(template, year, start_quarter, quarter_count):
    """Create back-to-back shifts of template.days_required days covering the quarters.

    The last shift is cut at the end of the period. Shifts that already exist with
    the same title and start are skipped, so running this twice creates no duplicates.
    Returns the list of shifts that were created.
    """
    period_start, period_end = quarters_period(year, start_quarter, quarter_count)
    length = timedelta(days=template.days_required)
    existing = set(
        Shift.objects.filter(
            title=template.name,
            start__gte=_midnight(period_start),
            start__lt=_midnight(period_end),
        ).values_list("start", flat=True)
    )
    new_shifts = []
    cursor = period_start
    while cursor < period_end:
        start = _midnight(cursor)
        end = _midnight(min(cursor + length, period_end))
        if start not in existing:
            new_shifts.append(Shift(title=template.name, start=start, end=end))
        cursor += length
    return Shift.objects.bulk_create(new_shifts)
