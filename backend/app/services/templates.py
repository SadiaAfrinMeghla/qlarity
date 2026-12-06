"""Templates: reusable guidance for the AI, shared by every project."""

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from ..models.project import utc_now
from ..models.template import Template


class TemplateNotFoundError(Exception):
    pass


class TemplateNameTakenError(Exception):
    pass


def list_templates(session: Session, kind: str | None = None) -> list[Template]:
    query = select(Template)
    if kind:
        query = query.where(Template.kind == kind)
    return list(session.exec(query.order_by(Template.name, Template.id)).all())


def get_template(session: Session, template_id: int, kind: str | None = None) -> Template:
    template = session.get(Template, template_id)
    if template is None or (kind is not None and template.kind != kind):
        raise TemplateNotFoundError(template_id)
    return template


def _taken(session: Session, kind: str, name: str, except_id: int | None = None) -> bool:
    return any(t.id != except_id and t.name.casefold() == name.casefold() for t in list_templates(session, kind))


def _commit(session: Session, name: str) -> None:
    try:
        session.commit()
    except IntegrityError:  # two saves at once: the database's unique rule fired
        session.rollback()
        raise TemplateNameTakenError(name) from None


def create_template(session: Session, kind: str, name: str, instructions: str) -> Template:
    if _taken(session, kind, name):
        raise TemplateNameTakenError(name)
    template = Template(kind=kind, name=name, instructions=instructions)
    session.add(template)
    _commit(session, name)
    session.refresh(template)
    return template


def update_template(
    session: Session, template_id: int, name: str | None = None, instructions: str | None = None
) -> Template:
    template = get_template(session, template_id)
    if name is not None:
        if _taken(session, template.kind, name, except_id=template.id):
            raise TemplateNameTakenError(name)
        template.name = name
    if instructions is not None:
        template.instructions = instructions
    template.updated_at = utc_now()
    session.add(template)
    _commit(session, template.name)
    session.refresh(template)
    return template


def delete_template(session: Session, template_id: int) -> None:
    """Analyses made with it keep their own copy of its name, so nothing else changes."""
    session.delete(get_template(session, template_id))
    session.commit()


def guidance(template: Template | None, notes: str) -> str:
    """The template's instructions and this run's notes as one block for the AI. Empty if there is neither."""
    parts = []
    if template and template.instructions.strip():
        parts.append(f'Template "{template.name}":\n{template.instructions.strip()}')
    if notes.strip():
        parts.append(f"Notes for this analysis:\n{notes.strip()}")
    return "\n\n".join(parts)
