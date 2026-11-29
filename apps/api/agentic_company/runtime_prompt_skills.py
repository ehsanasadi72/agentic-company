"""Select administrator-activated guidance within the Agent's declared scope."""
from dataclasses import dataclass
import json

from agentic_company.db import ActiveSkillRow, AgentProfileRow, SkillRevisionRow
from agentic_company.model_runs import ModelRunError
from agentic_company.skills_api import SkillManifest, fingerprint


PROMPT_SKILL_LIMIT = 3


def select_prompt_skills(session, agent, scope):
    selected, trace = [], []
    try:
        declared = json.loads(agent.skill_ids_json)
    except (ValueError, TypeError):
        declared = []
    if not isinstance(declared, list):
        return selected, trace
    seen = set()
    for slug in declared:
        if not isinstance(slug, str) or slug in seen:
            continue
        seen.add(slug)
        if len(seen) > PROMPT_SKILL_LIMIT:
            trace.append({"slug": slug, "status": "outside_limit"})
            continue
        pointer = session.get(ActiveSkillRow, (agent.workspace_id, slug), populate_existing=True)
        if not pointer or not pointer.revision_id:
            trace.append({"slug": slug, "status": "inactive"})
            continue
        revision = session.get(SkillRevisionRow, pointer.revision_id)
        try:
            manifest = SkillManifest.model_validate_json(revision.manifest_json) if revision else None
            valid = bool(revision and manifest and revision.workspace_id == agent.workspace_id
                and revision.slug == slug and manifest.slug == slug and revision.evaluation_state == "schema_valid"
                and revision.content_sha256 == fingerprint(manifest))
        except (ValueError, TypeError):
            valid = False
        if not valid:
            raise ValueError("ACTIVE_SKILL_INTEGRITY_FAILED")
        if manifest.scope != scope:
            trace.append({"slug": slug, "status": "different_scope"})
            continue
        trace.append({"slug": slug, "status": "selected"})
        selected.append((revision, manifest, pointer.generation))
    return selected, trace


@dataclass(frozen=True)
class PromptSkills:
    scope: str
    revisions: list[tuple[SkillRevisionRow, SkillManifest, int]]

    @property
    def pin(self):
        return json.dumps({"scope": self.scope, "revisions": [
            {"slug": revision.slug, "revision_id": revision.id, "version": revision.version,
             "content_sha256": revision.content_sha256, "generation": generation}
            for revision, _, generation in self.revisions]}, sort_keys=True, separators=(",", ":"))

    def messages(self, messages: list[dict], input_bound: int) -> list[dict]:
        if not self.revisions:
            return messages
        instructions = "\n\n".join(f"{manifest.title}\n{manifest.instructions}" for _, manifest, _ in self.revisions)
        combined = [{"role": "system", "content":
                     "Workspace role guidance. Follow the current task and its authorized capabilities.\n\n" + instructions},
                    *messages]
        if len(json.dumps(combined, ensure_ascii=False, separators=(",", ":")).encode()) > input_bound - 512:
            raise ModelRunError("SKILL_CONTEXT_TOO_LARGE")
        return combined


def prompt_skills_for_agent(session, workspace_id, agent_id, scope):
    agent = session.get(AgentProfileRow, agent_id, populate_existing=True)
    if not agent or agent.workspace_id != workspace_id or not agent.enabled:
        raise ModelRunError("SKILL_AGENT_UNAVAILABLE")
    try:
        revisions, _ = select_prompt_skills(session, agent, scope)
    except ValueError:
        raise ModelRunError("ACTIVE_SKILL_INTEGRITY_FAILED") from None
    return PromptSkills(scope, revisions)


def checked_run_prompt_skills(session, run):
    if run.prompt_skill_pins_json is None:
        return PromptSkills("conversation", [])
    try:
        scope = json.loads(run.prompt_skill_pins_json)["scope"]
    except (ValueError, KeyError, TypeError):
        raise ModelRunError("RUN_PROMPT_SKILLS_CHANGED") from None
    if scope not in ("conversation", "planning"):
        raise ModelRunError("RUN_PROMPT_SKILLS_CHANGED")
    skills = prompt_skills_for_agent(session, run.workspace_id, run.agent_id, scope)
    if skills.pin != run.prompt_skill_pins_json:
        raise ModelRunError("RUN_PROMPT_SKILLS_CHANGED")
    return skills
