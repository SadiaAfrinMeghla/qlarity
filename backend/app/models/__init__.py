"""Database tables. Import every model here so init_db() can create them."""

from .analysis import Analysis
from .project import Project, ProjectStatus
from .requirement import Question, QuestionStatus, Requirement, RequirementOrigin
from .requirement_file import FileStatus, RequirementFile
from .scenario import Priority, Scenario, ScenarioRequirement, ScenarioSet, ScenarioType
from .test_plan import PlanStatus, TestPlan

__all__ = [
    "Analysis",
    "FileStatus",
    "PlanStatus",
    "Priority",
    "Project",
    "ProjectStatus",
    "Question",
    "QuestionStatus",
    "Requirement",
    "RequirementFile",
    "RequirementOrigin",
    "Scenario",
    "ScenarioRequirement",
    "ScenarioSet",
    "ScenarioType",
    "TestPlan",
]
