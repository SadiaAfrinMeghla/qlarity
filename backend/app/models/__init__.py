"""Database tables. Import every model here so init_db() can create them."""

from .analysis import Analysis
from .feature import DEFAULT_FEATURE, Feature, FileFeature
from .project import Project, ProjectStatus
from .requirement import Question, QuestionStatus, Requirement, RequirementOrigin
from .requirement_file import FileStatus, RequirementFile
from .scenario import Priority, Scenario, ScenarioRequirement, ScenarioSet, ScenarioType
from .template import Template
from .test_case import Automation, ExecutionStatus, TestCase, TestCaseSet
from .test_case_format import TestCaseFormat
from .test_plan import PlanStatus, TestPlan

__all__ = [
    "Analysis",
    "Automation",
    "DEFAULT_FEATURE",
    "ExecutionStatus",
    "Feature",
    "FileFeature",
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
    "Template",
    "TestCase",
    "TestCaseFormat",
    "TestCaseSet",
    "TestPlan",
]
