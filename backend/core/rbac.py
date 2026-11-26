"""Permission codes and the baseline roles (spec 06 §4).

Code checks permission codes, never role names: a role is only a bundle of
permissions, so new roles need no code changes. The database rows are created
by migration 0002_seed_roles_permissions; a test keeps the two in sync.
"""


class Perm:
    # Courses
    COURSE_READ = 'COURSE_READ'
    COURSE_WRITE = 'COURSE_WRITE'
    COURSE_ARCHIVE = 'COURSE_ARCHIVE'
    # Participants (Process A)
    PARTICIPANT_READ = 'PARTICIPANT_READ'
    PARTICIPANT_WRITE = 'PARTICIPANT_WRITE'
    PAYMENT_ALLOCATE = 'PAYMENT_ALLOCATE'
    REFUND_APPROVE = 'REFUND_APPROVE'
    # Trainers (Process B)
    TRAINER_READ = 'TRAINER_READ'
    TRAINER_WRITE = 'TRAINER_WRITE'
    ASSIGNMENT_WRITE = 'ASSIGNMENT_WRITE'
    CONTRACT_APPROVE = 'CONTRACT_APPROVE'
    # Finance
    CALCULATION_RUN = 'CALCULATION_RUN'
    CALCULATION_APPROVE = 'CALCULATION_APPROVE'
    PAYOUT_CONFIRM = 'PAYOUT_CONFIRM'
    # Compliance
    COMPLIANCE_READ = 'COMPLIANCE_READ'
    COMPLIANCE_WRITE = 'COMPLIANCE_WRITE'
    COMPLIANCE_EXPORT = 'COMPLIANCE_EXPORT'
    # Reporting (Process C)
    REPORT_VIEW = 'REPORT_VIEW'
    EXPORT_GENERATE = 'EXPORT_GENERATE'
    EXPORT_APPROVE = 'EXPORT_APPROVE'
    ACCOUNTING_APPROVE = 'ACCOUNTING_APPROVE'
    # System
    USER_ADMIN = 'USER_ADMIN'
    SETTINGS_WRITE = 'SETTINGS_WRITE'
    AUDIT_READ = 'AUDIT_READ'


ALL_PERMISSIONS = sorted(value for name, value in vars(Perm).items() if name.isupper())


class RoleCode:
    ADMIN = 'ADMIN'
    ACCOUNTANT = 'ACCOUNTANT'


# Role → permissions, derived from the specs (references in brackets).
# ADMIN runs operations; ACCOUNTANT checks finance and compliance. Calculating
# and approving fees is ACCOUNTANT only (separation of duties, spec 03 B-CMD-11/12).
ROLE_PERMISSIONS = {
    RoleCode.ADMIN: sorted([
        Perm.COURSE_READ, Perm.COURSE_WRITE, Perm.COURSE_ARCHIVE,               # 06 §4.1
        Perm.PARTICIPANT_READ, Perm.PARTICIPANT_WRITE,                            # 04 §6 commands
        Perm.PAYMENT_ALLOCATE, Perm.REFUND_APPROVE,                               # 04: ADMIN/ACCOUNTANT
        Perm.TRAINER_READ, Perm.TRAINER_WRITE, Perm.ASSIGNMENT_WRITE,             # 03 B-CMD-01…04
        Perm.CONTRACT_APPROVE,                                                    # 03 B-CMD-05
        Perm.PAYOUT_CONFIRM,                                                      # 03 B-CMD-13/14
        Perm.COMPLIANCE_READ, Perm.COMPLIANCE_WRITE,                              # 03 B-CMD-06/07 (declarations)
        Perm.REPORT_VIEW,                                                         # 06 §4.1
        Perm.USER_ADMIN, Perm.SETTINGS_WRITE, Perm.AUDIT_READ,                    # 06 §4.1/4.2
    ]),
    RoleCode.ACCOUNTANT: sorted([
        Perm.COURSE_READ, Perm.PARTICIPANT_READ, Perm.TRAINER_READ,               # read access to operations
        Perm.PAYMENT_ALLOCATE, Perm.REFUND_APPROVE,                               # 04: ADMIN/ACCOUNTANT
        Perm.CALCULATION_RUN, Perm.CALCULATION_APPROVE,                           # 03 B-CMD-11/12
        Perm.PAYOUT_CONFIRM,                                                      # 03 B-CMD-14
        Perm.COMPLIANCE_READ, Perm.COMPLIANCE_WRITE, Perm.COMPLIANCE_EXPORT,      # 03 B-CMD-15…18
        Perm.REPORT_VIEW, Perm.EXPORT_GENERATE, Perm.EXPORT_APPROVE,              # 06 §4.1
        Perm.ACCOUNTING_APPROVE,                                                  # 05 (period lock)
        Perm.AUDIT_READ,
    ]),
}
