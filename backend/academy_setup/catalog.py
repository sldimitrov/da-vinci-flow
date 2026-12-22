"""The academy's courses: IDs („ID номера на курсове“) and prices („Цени на курсове“), received 2026-12-22.

Public course names and prices only. People and company details never go here: they come from the
private setup file (academy_setup.domain.setup_file).
"""
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class CatalogCourse:
    name: str
    installment_price: Decimal | None = None  # EUR, paid in instalments: the course's standard price
    one_time_price: Decimal | None = None     # EUR, paid at once: a discount agreed per enrollment


# No price in the document: 01-PYTHON and the individual lessons (16, 17).
# 14-SMM has the price of the advanced course („за напреднали“), confirmed 2026-12-22; the beginners' one has no ID.
COURSES = {
    '01-PYTHON': CatalogCourse(
        'Основи на програмирането с Python: От нулата до първия проект'),
    '02-DESIGN': CatalogCourse(
        'Основи на графичния дизайн',
        Decimal('243.00'), Decimal('229.00')),
    '03-YOUTUBE': CatalogCourse(
        'Създаване на дигитален бранд в YouTube',
        Decimal('316.00'), Decimal('299.00')),
    '04-PROMPT': CatalogCourse(
        'Prompt Engineering: Говори езика на AI',
        Decimal('336.00'), Decimal('319.00')),
    '05-VIBE': CatalogCourse(
        'Vibe Coding: Създай своето приложение с думи',
        Decimal('336.00'), Decimal('319.00')),
    '06-IT37': CatalogCourse(
        'Компютърно моделиране и ИТ (III–VII клас)',
        Decimal('316.00'), Decimal('299.00')),
    '07-MATH6': CatalogCourse(
        'Математика за VI клас',
        Decimal('316.00'), Decimal('299.00')),
    '08-MATH5': CatalogCourse(
        'Математика за V клас',
        Decimal('316.00'), Decimal('299.00')),
    '09-YOUTUBE912': CatalogCourse(
        'Създаване на дигитален бранд в YouTube (9–12 клас)',
        Decimal('316.00'), Decimal('299.00')),
    '10-REACT': CatalogCourse(
        'Уеб разработка: От нулата до първото React приложение',
        Decimal('316.00'), Decimal('299.00')),
    '11-WEB': CatalogCourse(
        'Уеб разработка: От нулата до първия сайт',
        Decimal('276.00'), Decimal('259.00')),
    '12-DAVINCI': CatalogCourse(
        'Постпродукция на съдържание за социалните мрежи (DaVinci Resolve)',
        Decimal('380.00'), Decimal('359.00')),
    '13-CAPCUT': CatalogCourse(
        'Постпродукция на съдържание за социалните мрежи с CapCut',
        Decimal('296.00'), Decimal('279.00')),
    '14-SMM': CatalogCourse(
        'Управление на рекламни кампании в социалните мрежи (FB и IG)',
        Decimal('316.00'), Decimal('299.00')),
    '15-WP': CatalogCourse(
        'Създаване и маркетинг на онлайн магазин с WordPress и WooCommerce',
        Decimal('316.00'), Decimal('299.00')),
    '16-MATH5IND': CatalogCourse(
        'Индивидуални уроци по математика (5. клас)'),
    '17-MATH6IND': CatalogCourse(
        'Индивидуални уроци по математика (6. клас)'),
}
