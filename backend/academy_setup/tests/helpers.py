"""A synthetic setup file, never real people."""
import copy
import json

from demo_data.synthetic import synthetic_egn, synthetic_iban

SETUP = {
    'company': {'legal_name': 'Тест ООД', 'eik': '999000111', 'registered_address': 'ул. Тестова 1, Пловдив',
                'default_currency': 'EUR', 'representative_name': 'Тест Представител'},
    'course_dates': {'start': '2027-01-04', 'end': '2027-06-30'},
    'users': [{'full_name': 'Тестер 1', 'email': 'tester1@example.test'},
              {'full_name': 'Тестер 2', 'email': 'tester2@example.test'}],
    'trainers': [
        {'first_name': 'Анна', 'last_name': 'Тестова', 'email': 'anna@example.test', 'courses': ['01-PYTHON', '11-WEB']},
        {'first_name': 'Борис', 'last_name': 'Тестов', 'address': 'ул. Тестова 2', 'personal_id_type': 'EGN',
         'personal_id': synthetic_egn(900), 'payout_iban': synthetic_iban(900), 'courses': ['02-DESIGN']},
        {'first_name': 'Вера', 'last_name': 'Тестова'},
    ],
}


def setup_data() -> dict:
    return copy.deepcopy(SETUP)


def setup_bytes(data: dict | None = None) -> bytes:
    return json.dumps(data or SETUP, ensure_ascii=False).encode('utf-8')
