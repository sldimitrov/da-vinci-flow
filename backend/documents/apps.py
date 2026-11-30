from django.apps import AppConfig


class DocumentsConfig(AppConfig):
    """Document generation (spec 10). Proof of concept: render DOCX templates on demand, nothing stored yet."""

    name = 'documents'
