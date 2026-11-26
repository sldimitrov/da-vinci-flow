"""Render a DOCX template with data (spec 10 §11–12).

Templates are Word files with docxtpl placeholders (`{{ trainer.full_name }}`).
The rules from spec 10 §11.1 apply:
- sandboxed Jinja: a template cannot call Python, the filesystem or the network;
- strict undefined: a placeholder without data fails the render instead of printing nothing;
- values are escaped for the DOCX XML.
Context values are already formatted strings (documents.formatting); templates do no arithmetic.
"""
from io import BytesIO
from pathlib import Path

from docxtpl import DocxTemplate
from jinja2 import StrictUndefined, TemplateError
from jinja2.sandbox import SandboxedEnvironment

from shared.domain.errors import DomainError

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / 'docx_templates'
DOCX_MIME = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'


def docx_render(*, template_name: str, context: dict) -> bytes:
    path = TEMPLATES_DIR / template_name
    if not path.is_file():
        raise DomainError('DOCUMENT_TEMPLATE_MISSING', f'No template "{template_name}".', http_status=500)
    template = DocxTemplate(path)
    environment = SandboxedEnvironment(undefined=StrictUndefined, autoescape=True)
    try:
        template.render(context, jinja_env=environment, autoescape=True)
    except TemplateError as exc:
        # A missing or wrong placeholder is a template/context bug, never a silent blank.
        raise DomainError('DOCUMENT_RENDER_FAILED', 'The document could not be generated.',
                          details={'template': template_name, 'reason': str(exc)}, http_status=500) from exc
    output = BytesIO()
    template.save(output)
    return output.getvalue()
