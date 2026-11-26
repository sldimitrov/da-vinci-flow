"""Business-rule errors raised by services and domain code (spec 06 §6.2).

    raise DomainError('COURSE_INVALID_STATE', 'Course cannot be started from DRAFT.',
                      details={'current_state': 'DRAFT', 'action': 'start'})

The API turns them into the standard error object: 409 (state conflict) by
default, or another status where a rule says so.
"""


class DomainError(Exception):
    def __init__(self, code, message, *, details=None, http_status=409):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}
        self.http_status = http_status
