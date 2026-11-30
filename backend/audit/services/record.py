"""Recording audit events (spec 06 §10).

Call record_audit() from a service command, inside the same
transaction.atomic() block as the change it describes, so the change and its
audit event are saved together or not at all. Never from signals (ADR-0001).

    with transaction.atomic():
        course = Course.objects.create(...)
        record_audit(
            actor=user, action='COURSE_CREATED', resource=course,
            after=snapshot(course, COURSE_AUDIT_FIELDS),
        )
"""
import datetime
import decimal
import uuid

from django.db import connection

from audit.models import ActorType, AuditEvent
from shared.observability.context import get_request_id

# Field names that must never end up in an audit snapshot (spec 06 §10, spec 09).
FORBIDDEN_FIELD_WORDS = ('password', 'secret', 'token', 'egn', 'iban', 'personal_id', 'session')


class AuditError(Exception):
    pass


def snapshot(instance, fields):
    """JSON-safe dict of the given (allowlisted) fields of a model instance."""
    _check_allowed(fields)
    return {field: _json_safe(getattr(instance, field)) for field in fields}


def record_audit(*, actor, action, resource=None, resource_type=None, resource_id=None,
                 company=None, before=None, after=None, metadata=None, ip_address=None):
    """Append one audit event.

    actor:     the User who acted, or None for a system job (pass the job's ID
               in metadata as 'job_id').
    action:    stable UPPER_SNAKE_CASE code, e.g. COURSE_CREATED.
    resource:  the model instance acted on; or pass resource_type + resource_id.
    company:   defaults to resource.company, then actor.company.
    before/after: dicts from snapshot(); allowlisted, never secrets.
    """
    if not connection.in_atomic_block:
        raise AuditError('record_audit() must run inside the transaction.atomic() of the change it records.')

    if resource is not None:
        resource_type = resource_type or type(resource).__name__
        resource_id = resource_id or resource.pk
    if not resource_type or not resource_id:
        raise AuditError('An audit event needs a resource (instance, or resource_type + resource_id).')

    company = company or getattr(resource, 'company', None) or getattr(actor, 'company', None)
    if company is None:
        raise AuditError('An audit event needs a company (from the resource, the actor, or passed explicitly).')

    for data in (before, after, metadata):
        if data:
            _check_allowed(data.keys())

    if actor is not None:
        actor_type, actor_id = ActorType.USER, actor.pk
    else:
        job_id = (metadata or {}).get('job_id')
        actor_type, actor_id = ActorType.SYSTEM_JOB, uuid.UUID(str(job_id)) if job_id else None

    return AuditEvent.objects.create(
        company=company,
        actor_type=actor_type,
        actor_id=actor_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        request_id=get_request_id(),
        ip_address=ip_address,
        before_json=before,
        after_json=after,
        metadata_json=metadata or {},
    )


def _check_allowed(field_names):
    for name in field_names:
        if any(word in str(name).lower() for word in FORBIDDEN_FIELD_WORDS):
            raise AuditError(f'Field "{name}" must never be written to the audit trail.')


def _json_safe(value):
    if isinstance(value, (uuid.UUID, decimal.Decimal)):
        return str(value)
    if isinstance(value, (datetime.date, datetime.datetime)):
        return value.isoformat()
    if hasattr(value, 'pk'):  # related object: store its ID only
        return str(value.pk)
    return value
