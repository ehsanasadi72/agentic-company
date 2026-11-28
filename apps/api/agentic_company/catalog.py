"""Built-in starter operating-model blueprints.

This is a temporary read-only catalog. Persisted, versioned, user-defined
blueprints will be added without changing the Workspace API's basic shape.
"""

from typing import Literal

from pydantic import BaseModel


class Blueprint(BaseModel):
    id: str
    name: str
    operating_model: Literal["company", "team", "project", "mission", "custom"]
    description: str
    starter_roles: list[str]


BLUEPRINTS: tuple[Blueprint, ...] = (
    Blueprint(
        id="autonomous-company",
        name="AI Company",
        operating_model="company",
        description="A director, accountable managers and collaborating teams.",
        starter_roles=["Director", "Manager", "Specialist"],
    ),
    Blueprint(
        id="collaborative-team",
        name="Agent Team",
        operating_model="team",
        description="Peers with a shared goal and clear ownership.",
        starter_roles=["Team Lead", "Specialist", "Researcher"],
    ),
    Blueprint(
        id="software-studio",
        name="Software Studio",
        operating_model="project",
        description="Develop, review and deliver changes to software projects.",
        starter_roles=["Project Manager", "Developer", "Reviewer"],
    ),
    Blueprint(
        id="focused-mission",
        name="Focused Mission",
        operating_model="mission",
        description="A temporary team for a bounded, measurable outcome.",
        starter_roles=["Coordinator", "Executor"],
    ),
    Blueprint(
        id="research-lab",
        name="Research Lab",
        operating_model="mission",
        description="Investigate a question before deciding what to build.",
        starter_roles=["Researcher", "Analyst"],
    ),
    Blueprint(
        id="blank",
        name="Start from Blank",
        operating_model="custom",
        description="An empty canvas with no imposed hierarchy.",
        starter_roles=[],
    ),
)

BY_ID = {blueprint.id: blueprint for blueprint in BLUEPRINTS}
