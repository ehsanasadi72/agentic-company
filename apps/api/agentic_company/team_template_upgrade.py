"""Compute changes to a materialized team from two declared template versions."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from agentic_company.db import AgentProfileRow, OrganizationMembershipRow, OrganizationRelationRow, OrganizationTeamRow
from agentic_company.organization_templates import OrganizationTemplate, TeamTemplateApplication, reporting_conflict


@dataclass
class TeamTemplateUpgrade:
    changes: list[dict] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)
    role_updates: dict[str, dict] = field(default_factory=dict)
    versions: dict[str, int] = field(default_factory=dict)
    new_roles: dict[str, dict] = field(default_factory=dict)
    added_edges: list[tuple[str, str, str]] = field(default_factory=list)
    team_name: str = ""

    def compare(self, label, original, current, incoming):
        if incoming == original:
            return current
        if current == incoming:
            self.changes.append({"field": label, "before": current, "after": incoming, "action": "already_present"})
            return current
        if current != original:
            self.conflicts.append(f"{label} was edited after the template was applied")
            self.changes.append({"field": label, "before": current, "after": incoming, "action": "conflict"})
            return current
        self.changes.append({"field": label, "before": current, "after": incoming, "action": "update"})
        return incoming

    def response(self, team: OrganizationTeamRow, template_id: str, version: int,
                 origin: TeamTemplateApplication, incoming: OrganizationTemplate):
        result = {"template_id": template_id, "version": version, "team_name": self.team_name,
                  "agents": [], "relations": [], "conflicts": self.conflicts,
                  "upgrade": {"team_id": team.id, "from_version": origin.version, "changes": self.changes}}
        content = {"workspace_id": team.workspace_id, "baseline": origin.model_dump(), "target": incoming.model_dump(),
                   "current_team_name": team.name, "profile_versions": self.versions, **result}
        digest = hashlib.sha256(json.dumps(content, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        return {**result, "plan_sha256": digest}


def review_team_template_upgrade(session: Session, team: OrganizationTeamRow,
                                 origin: TeamTemplateApplication, incoming: OrganizationTemplate, *, lock_profiles=False):
    review = TeamTemplateUpgrade()
    wid = team.workspace_id
    review.team_name = review.compare("Team name", origin.definition.team_name.strip(), team.name, incoming.team_name.strip())
    if not review.team_name:
        review.conflicts.append("The incoming Team name is empty")
    elif review.team_name != team.name and session.scalar(select(OrganizationTeamRow.id).where(
        OrganizationTeamRow.workspace_id == wid, OrganizationTeamRow.name == review.team_name,
    )):
        review.conflicts.append("The incoming Team name is already in use")

    baseline_ids = set(origin.role_agents.values())
    member_profiles = select(AgentProfileRow).join(
        OrganizationMembershipRow, OrganizationMembershipRow.agent_id == AgentProfileRow.id,
    ).where(
        AgentProfileRow.workspace_id == wid, OrganizationMembershipRow.workspace_id == wid,
        OrganizationMembershipRow.team_id == team.id, AgentProfileRow.id.in_(baseline_ids),
    ).order_by(AgentProfileRow.id)
    if lock_profiles:
        member_profiles = member_profiles.with_for_update(of=AgentProfileRow)
    members = {agent.id: agent for agent in session.scalars(member_profiles)}
    shared = set(session.scalars(select(OrganizationMembershipRow.agent_id).where(
        OrganizationMembershipRow.workspace_id == wid, OrganizationMembershipRow.team_id != team.id,
        OrganizationMembershipRow.agent_id.in_(baseline_ids),
    )))
    old_roles = {role.key: role for role in origin.definition.roles}
    new_roles = {role.key: role for role in incoming.roles}
    for key, previous in old_roles.items():
        role = new_roles.get(key)
        profile = members.get(origin.role_agents.get(key))
        if role is None:
            if profile:
                review.changes.append({"field": f"Role {key}", "before": profile.name, "after": profile.name,
                                       "action": "retain_member"})
            continue
        if profile is None:
            review.conflicts.append(f"Mapped Agent for role {key} is no longer a Team member")
            continue
        review.versions[profile.id] = profile.version
        fields = {
            "role": ("Title", previous.title, profile.role, role.title),
            "capabilities_json": ("Capabilities", previous.capabilities, json.loads(profile.capabilities_json),
                                  role.capabilities),
            "skill_ids_json": ("Skills", previous.skills, json.loads(profile.skill_ids_json), role.skills),
        }
        updates = {}
        for column, (label, baseline, actual, target) in fields.items():
            reviewed = review.compare(f"{key} · {label}", baseline, actual, target)
            if reviewed != actual:
                updates[column] = json.dumps(reviewed) if isinstance(reviewed, list) else reviewed
        if updates:
            if profile.id in shared:
                review.conflicts.append(f"Role {key} uses an Agent shared with another Team")
            else:
                review.role_updates[profile.id] = updates

    for key, role in new_roles.items():
        if key not in old_roles:
            name = f"{review.team_name}: {role.title}"[:120]
            review.new_roles[key] = {"name": name, "role": role.title, "capabilities_json": json.dumps(role.capabilities),
                                     "skill_ids_json": json.dumps(role.skills)}
            review.changes.append({"field": f"Role {key}", "before": None,
                                   "after": {**role.model_dump(exclude={"key"}), "name": name}, "action": "add"})
    names = [role["name"] for role in review.new_roles.values()]
    if len(set(names)) != len(names) or (names and session.scalar(select(AgentProfileRow.id).where(
        AgentProfileRow.workspace_id == wid, AgentProfileRow.name.in_(names),
    ).limit(1))):
        review.conflicts.append("A new role generates an Agent name that is already in use")

    previous_edges = dict.fromkeys((edge.source, edge.target, edge.kind) for edge in origin.definition.edges)
    next_edges = dict.fromkeys((edge.source, edge.target, edge.kind) for edge in incoming.edges)
    relationships = set(session.execute(select(
        OrganizationRelationRow.source_id, OrganizationRelationRow.target_id, OrganizationRelationRow.kind,
    ).where(OrganizationRelationRow.workspace_id == wid,
            (OrganizationRelationRow.kind == "reports_to") |
            (OrganizationRelationRow.source_id.in_(baseline_ids) & OrganizationRelationRow.target_id.in_(baseline_ids)))).all())
    for source, target, kind in previous_edges:
        edge = (source, target, kind)
        label = f"{source} → {target} · {kind.replace('_', ' ')}"
        if edge not in next_edges and (origin.role_agents.get(source), origin.role_agents.get(target), kind) in relationships:
            review.conflicts.append(f"Review and remove the existing relationship before updating: {label}")
            review.changes.append({"field": label, "before": "Connected", "after": None, "action": "conflict"})

    planned_ids = {**origin.role_agents, **{key: f"new:{key}" for key in review.new_roles}}
    for source, target, kind in next_edges:
        if (source, target, kind) not in previous_edges:
            existing = (planned_ids[source], planned_ids[target], kind) in relationships
            label = f"{source} → {target} · {kind.replace('_', ' ')}"
            review.changes.append({"field": label, "before": "Connected" if existing else None,
                                   "after": "Connected", "action": "already_present" if existing else "add"})
            if not existing:
                if planned_ids[source] in shared or planned_ids[target] in shared:
                    review.conflicts.append(f"The new relationship changes a shared Agent: {label}")
                else:
                    review.added_edges.append((source, target, kind))
    if any(kind == "reports_to" for _, _, kind in review.added_edges):
        problem = reporting_conflict([*sorted(relationships), *((planned_ids[source], planned_ids[target], kind)
                                      for source, target, kind in review.added_edges)])
        if problem:
            review.conflicts.append(problem)
    return review
