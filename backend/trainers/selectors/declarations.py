"""Insurance declaration reads, limited to the user's company."""
from uuid import UUID

from core.models import User
from trainers.domain.declaration_rules import Blocker, DeclarationAnswers, MonthAnswers, confirm_blockers
from trainers.models import InsuranceDeclaration, TrainerAssignment


def declaration_current(*, assignment: TrainerAssignment) -> InsuranceDeclaration | None:
    """The latest version (the draft being filled, or the one in force)."""
    return assignment.declarations.order_by('-version_no').prefetch_related('months').first()


def declaration_get(*, user: User, declaration_id: UUID) -> InsuranceDeclaration | None:
    return (InsuranceDeclaration.objects.filter(assignment__company=user.company, pk=declaration_id)
            .select_related('assignment__trainer', 'assignment__course', 'assignment__company')
            .prefetch_related('months').first())


def declaration_blockers(*, declaration: InsuranceDeclaration) -> list[Blocker]:
    """What is still missing before this declaration can be confirmed."""
    return confirm_blockers(
        DeclarationAnswers(declared_at=declaration.declared_at, self_insured=declaration.self_insured,
                           pensioner=declaration.pensioner),
        [MonthAnswers(period_month=m.period_month, insured_on_other_ground=m.insured_on_other_ground,
                      other_income_known=m.other_income_known, other_insurable_income=m.other_insurable_income)
         for m in declaration.months.all()],
    )
