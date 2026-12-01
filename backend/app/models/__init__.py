"""Database tables. Import every model here so init_db() can create them."""

from .project import Project, ProjectStatus

__all__ = ["Project", "ProjectStatus"]
