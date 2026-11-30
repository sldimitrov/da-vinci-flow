"""Participant and payer read queries, limited to the user's company."""
from django.db.models import Q

from participants.models import Participant, Payer


def list_participants(user, *, search=None, status=None):
    participants = Participant.objects.filter(company=user.company)
    if status:
        participants = participants.filter(status=status)
    if search:
        for word in search.split():
            participants = participants.filter(
                Q(first_name__icontains=word) | Q(last_name__icontains=word) | Q(code__icontains=word)
                | Q(email__icontains=word) | Q(phone__icontains=word)
            )
    return participants.order_by('last_name', 'first_name', 'code')


def get_participant(user, participant_id):
    return Participant.objects.filter(company=user.company, pk=participant_id).first()


def list_payers(user, *, search=None):
    payers = Payer.objects.filter(company=user.company, status=Payer.Status.ACTIVE)
    if search:
        payers = payers.filter(Q(display_name__icontains=search) | Q(company_identifier__icontains=search)
                               | Q(email__icontains=search) | Q(phone__icontains=search))
    return payers.order_by('display_name')


def get_payer(user, payer_id):
    return Payer.objects.filter(company=user.company, pk=payer_id).first()
