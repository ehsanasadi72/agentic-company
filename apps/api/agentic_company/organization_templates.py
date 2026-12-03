"""Declarative organization starter templates.

These are copyable *configuration*, not hardwired execution topologies.
Future users may store custom templates with the same schema.
"""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from agentic_company.release import API_VERSION


RelationKind = Literal["reports_to", "consults", "delegates_to", "escalates_to", "reviews_for", "peers"]
CollaborationKind = Literal["consult", "delegate", "handoff", "escalate", "report"]


class TemplateRole(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str = Field(pattern=r"^[a-z][a-z0-9_-]{1,39}$")
    title: str = Field(min_length=2, max_length=100)
    capabilities: list[str] = Field(default_factory=list, max_length=15)
    skills: list[str] = Field(default_factory=list, max_length=15)


class TemplateEdge(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: str
    target: str
    kind: RelationKind


class OrganizationTemplate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=2, max_length=90)
    team_name: str = Field(min_length=2, max_length=90)
    roles: list[TemplateRole] = Field(default_factory=list, max_length=20)
    edges: list[TemplateEdge] = Field(default_factory=list, max_length=40)

    @model_validator(mode="after")
    def valid_roles(self):
        keys = [role.key for role in self.roles]
        if len(set(keys)) != len(keys):
            raise ValueError("Duplicate role keys")
        for edge in self.edges:
            if edge.source not in keys or edge.target not in keys or edge.source == edge.target:
                raise ValueError("Relation references missing/self role")
        return self


class BlueprintManifest(BaseModel):
    """Versioned declaration for one workspace team template."""

    model_config = ConfigDict(extra="forbid", strict=True)
    id: str = Field(pattern=r"^[a-z][a-z0-9]*(?:[.-][a-z0-9]+)+$", max_length=100)
    version: str = Field(pattern=r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$", max_length=24)
    core: str = Field(json_schema_extra={"const": API_VERSION})
    capability: Literal["organization-template"]
    scope: Literal["workspace"]
    effect: Literal["save-template"]
    required_role: Literal["workspace-admin"]
    execution: Literal["declarative"]

    @field_validator("core")
    @classmethod
    def compatible_core(cls, value: str) -> str:
        if value != API_VERSION:
            raise ValueError(f"This manifest requires core {API_VERSION}")
        return value


class PortableOrganizationTemplate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    format: Literal["agentic_company.organization-template.v1"]
    definition: OrganizationTemplate
    manifest: BlueprintManifest | None = None


class TeamTemplateApplication(BaseModel):
    model_config = ConfigDict(extra="forbid")
    template_id: str
    version: int
    definition: OrganizationTemplate
    role_agents: dict[str, str]

    @model_validator(mode="after")
    def validate_mapping(self):
        if set(self.role_agents) != {role.key for role in self.definition.roles}:
            raise ValueError("Missing or unknown materialized role keys")
        if len(set(self.role_agents.values())) != len(self.role_agents):
            raise ValueError("Materialized role keys require different profiles")
        return self


def template_changes(previous: OrganizationTemplate, incoming: OrganizationTemplate) -> list[dict]:
    def fields(definition: OrganizationTemplate) -> dict:
        return {
            "Team name": definition.team_name,
            **{f"Role {role.key}": role.model_dump(exclude={"key"}) for role in definition.roles},
            "Role order": [role.key for role in definition.roles],
            "Relationships": [edge.model_dump() for edge in definition.edges],
        }

    before, after = fields(previous), fields(incoming)
    return [{"field": field, "before": before.get(field), "after": after.get(field)}
            for field in dict.fromkeys([*before, *after]) if before.get(field) != after.get(field)]


def reporting_conflict(edges: list[tuple[str, str, str]]) -> str | None:
    managers: dict[str, str] = {}
    for source, target, kind in edges:
        if kind == "reports_to":
            if source in managers and managers[source] != target:
                return "An Agent can have only one reporting manager"
            managers[source] = target
    for source in managers:
        seen: set[str] = set()
        cursor = source
        while cursor in managers:
            if cursor in seen:
                return "Reporting hierarchy cycle"
            seen.add(cursor)
            cursor = managers[cursor]
    return None


BUILTINS: dict[str, OrganizationTemplate] = {
    "company": OrganizationTemplate(
        name="Autonomous Company", team_name="Company Operations",
        roles=[
            TemplateRole(key="director", title="Director", capabilities=["strategy", "coordination"]),
            TemplateRole(key="pm", title="Product Manager", capabilities=["planning", "acceptance"]),
            TemplateRole(key="dev", title="Developer", capabilities=["coding"]),
            TemplateRole(key="research", title="Researcher", capabilities=["research"]),
            TemplateRole(key="qa", title="QA Reviewer", capabilities=["review", "verification"]),
        ],
        edges=[
            TemplateEdge(source="pm", target="director", kind="reports_to"),
            TemplateEdge(source="dev", target="pm", kind="reports_to"),
            TemplateEdge(source="research", target="pm", kind="reports_to"),
            TemplateEdge(source="qa", target="pm", kind="reports_to"),
            TemplateEdge(source="dev", target="research", kind="consults"),
            TemplateEdge(source="dev", target="qa", kind="reviews_for"),
        ],
    ),
    "team": OrganizationTemplate(
        name="Collaborative Team", team_name="Engineering Team",
        roles=[
            TemplateRole(key="lead", title="Team Lead", capabilities=["coordination"]),
            TemplateRole(key="dev", title="Developer", capabilities=["coding"]),
            TemplateRole(key="research", title="Researcher", capabilities=["research"]),
            TemplateRole(key="qa", title="QA Reviewer", capabilities=["review"]),
        ],
        edges=[
            TemplateEdge(source="dev", target="lead", kind="reports_to"),
            TemplateEdge(source="qa", target="lead", kind="reports_to"),
            TemplateEdge(source="dev", target="research", kind="consults"),
        ],
    ),
    "project": OrganizationTemplate(
        name="Software Studio", team_name="Software Studio",
        roles=[
            TemplateRole(key="pm", title="Project Manager", capabilities=["planning"]),
            TemplateRole(key="dev", title="Developer", capabilities=["coding"]),
            TemplateRole(key="qa", title="QA Reviewer", capabilities=["review"]),
        ],
        edges=[
            TemplateEdge(source="dev", target="pm", kind="reports_to"),
            TemplateEdge(source="dev", target="qa", kind="reviews_for"),
        ],
    ),
    "mission": OrganizationTemplate(
        name="Focused Mission", team_name="Mission Crew",
        roles=[
            TemplateRole(key="coordinator", title="Coordinator", capabilities=["planning"]),
            TemplateRole(key="executor", title="Specialist", capabilities=["execution"]),
        ],
        edges=[TemplateEdge(source="executor", target="coordinator", kind="reports_to")],
    ),
    "research-writing-v1": OrganizationTemplate(
        name="Research and Writing", team_name="Research Studio",
        roles=[
            TemplateRole(key="researcher", title="Researcher", capabilities=["research", "source-analysis"]),
            TemplateRole(key="writer", title="Writer", capabilities=["writing", "synthesis"]),
        ],
        edges=[TemplateEdge(source="writer", target="researcher", kind="consults")],
    ),
    "engineering-verification-v1": OrganizationTemplate(
        name="Engineering and Verification", team_name="Engineering Studio",
        roles=[
            TemplateRole(key="engineer", title="Engineer", capabilities=["coding", "analysis"]),
            TemplateRole(key="reviewer", title="Independent Reviewer", capabilities=["review", "verification"]),
        ],
        edges=[TemplateEdge(source="engineer", target="reviewer", kind="reviews_for")],
    ),
    "custom": OrganizationTemplate(name="Blank Organization", team_name="New Team"),
}


# Versioned preset IDs are immutable; a new declaration must receive a new ID.
# Guidance is a reviewed suggestion, not an instruction, grant or active Skill.
NATIVE_PRESET_GUIDANCE = {
    "research-writing-v1": {
        "researcher": ("tool_use", "Collect scoped, cited sources and distinguish evidence from inference."),
        "writer": ("balanced", "Synthesize accepted sources into an exact, reviewable document."),
    },
    "engineering-verification-v1": {
        "engineer": ("tool_use", "Produce a bounded change and preserve exact revision evidence."),
        "reviewer": ("structured_output", "Review independently against the approved criteria; never self-approve."),
    },
}


def native_preset_guidance(template_id: str, role_key: str) -> dict:
    entry = NATIVE_PRESET_GUIDANCE.get(template_id, {}).get(role_key)
    if entry is None:
        return {}
    preset, guidance = entry
    return {"suggested_model_preset": preset, "suggested_guidance": guidance,
            "setup_required": ["Configure an enabled compatible model and price/capacity", 
                               "Review tool grants and Skill activation separately"]}
