"""Participant and payer commands."""
from django.db import transaction

from audit.services.record import record_audit, snapshot
from core.services.codes import next_code
from participants.models import Participant, Payer

# Contact details (email, phone) are personal data and stay out of the audit trail.
PARTICIPANT_AUDIT_FIELDS = ['code', 'first_name', 'last_name', 'status']
PAYER_AUDIT_FIELDS = ['type', 'display_name', 'status']


@transaction.atomic
def create_participant(*, user, first_name, last_name, email=None, phone=None):
    participant = Participant.objects.create(
        company=user.company,
        code=next_code(user.company, 'PRT'),
        first_name=first_name.strip(),
        last_name=last_name.strip(),
        email=email or None,
        phone=phone or None,
        created_by=user,
    )
    record_audit(actor=user, action='PARTICIPANT_CREATED', resource=participant,
                 after=snapshot(participant, PARTICIPANT_AUDIT_FIELDS))
    return participant


@transaction.atomic
def create_payer(*, user, display_name, type=Payer.Type.PERSON, company_identifier=None, billing_address=None,
                 email=None, phone=None):
    payer = Payer.objects.create(
        company=user.company,
        type=type,
        display_name=display_name.strip(),
        company_identifier=company_identifier or None,
        billing_address=billing_address or None,
        email=email or None,
        phone=phone or None,
        created_by=user,
    )
    record_audit(actor=user, action='PAYER_CREATED', resource=payer, after=snapshot(payer, PAYER_AUDIT_FIELDS))
    return payer
