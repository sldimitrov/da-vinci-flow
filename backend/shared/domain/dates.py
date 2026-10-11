"""Business dates. Timestamps are stored in UTC; due dates and "today" are
the company's local calendar day (BUSINESS_TIME_ZONE)."""
import datetime
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import timezone


def business_today() -> datetime.date:
    return timezone.now().astimezone(ZoneInfo(settings.BUSINESS_TIME_ZONE)).date()
