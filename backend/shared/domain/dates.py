"""Business dates. Timestamps are stored in UTC; due dates and "today" are
the company's local calendar day (BUSINESS_TIME_ZONE)."""
import datetime
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import timezone


def business_today() -> datetime.date:
    return business_date(timezone.now())


def business_date(moment: datetime.datetime) -> datetime.date:
    """The company's calendar day of a stored (UTC) timestamp, e.g. for "signed on"."""
    return moment.astimezone(ZoneInfo(settings.BUSINESS_TIME_ZONE)).date()
