"""The facts the net fee engine needs, read from the data (spec 11 §5; ADR-0003).

Month facts come from the confirmed insurance declaration (form 02), the birth year from the ЕГН
(or the birth date entered for an ЛНЧ), and the legal values from the ACTIVE rule set of each service
month (insurance) and of the planned payment date (tax).
"""
import datetime
from decimal import Decimal

from legal.selectors.rule_sets import rule_set_ref_for
from trainers.domain.declaration_rules import service_months
from trainers.domain.identity import PersonalIdType, egn_birth_date
from trainers.domain.net_fee import MonthFacts, NetFeeInput, birth_cohort
from trainers.models import InsuranceDeclaration, Trainer, TrainerAssignment


def trainer_birth_date(*, trainer: Trainer) -> datetime.date | None:
    if trainer.personal_id_type == PersonalIdType.EGN and trainer.personal_id:
        return egn_birth_date(trainer.personal_id)
    return trainer.birth_date


def net_fee_input(
    *,
    assignment: TrainerAssignment,
    declaration: InsuranceDeclaration,
    gross: Decimal,
    payment_date: datetime.date,
    month_amounts: list[Decimal] | None = None,
) -> NetFeeInput:
    answers = {row.period_month: row for row in declaration.months.all()}
    months = []
    for month in service_months(assignment.service_start_date, assignment.service_end_date):
        row = answers.get(month)
        months.append(MonthFacts(
            month=month,
            insured_elsewhere=row.insured_on_other_ground if row else None,
            # "Unknown" on the form is other_income_known = False: the engine can't use a guess.
            other_income=row.other_insurable_income if row and row.other_income_known is not False else None,
            max_reached=row.max_income_declared_reached if row else None,
        ))
    return NetFeeInput(
        gross=gross,
        months=tuple(months),
        self_insured=declaration.self_insured,
        q4_withholding_requested=declaration.q4_withholding_requested,
        birth_cohort=birth_cohort(trainer_birth_date(trainer=assignment.trainer)),
        payment_date=payment_date,
        rules_by_month={m.month: rule_set_ref_for(day=m.month) for m in months},
        tax_rules=rule_set_ref_for(day=payment_date),
        month_amounts=tuple(month_amounts) if month_amounts is not None else None,
    )
