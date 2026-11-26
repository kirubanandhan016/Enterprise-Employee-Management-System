"""Date and working-day utility functions."""

from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal


def count_business_days(start_date: date, end_date: date) -> Decimal:
    """Count inclusive Monday-Friday working days between two dates."""
    if end_date < start_date:
        raise ValueError("end_date must not precede start_date")
    days = 0
    current = start_date
    while current <= end_date:
        if current.weekday() < 5:
            days += 1
        current += timedelta(days=1)
    # Fall back to calendar days if employee applies exclusively on weekend
    if days == 0:
        days = (end_date - start_date).days + 1
    return Decimal(days).quantize(Decimal("0.01"))


def calculate_working_hours(check_in: datetime, check_out: datetime) -> Decimal:
    """Calculate elapsed hours between check-in and check-out rounded to 2 decimal places."""
    if check_out < check_in:
        raise ValueError("check_out must not precede check_in")
    hours = Decimal(str((check_out - check_in).total_seconds() / 3600))
    return hours.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
