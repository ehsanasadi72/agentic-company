"""The read-only audit counts mismatches without exposing row contents."""
from pathlib import Path
import hashlib
import sys
from datetime import date
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data_integrity_audit as audit_module
from agentic_company.security_models import SecurityAuditRow
from agentic_company.task_qa_gate import _canonical
from agentic_company.task_qa_registry import TaskQAReceiptRow
from agentic_company.db import (Base, ConversationMessageRow, ConversationRow, GoalObservationRow, MissionRow, MissionTaskEventRow,
                         GoalRow, ManagedArtifactRow, MissionTaskDependencyRow, MissionTaskRow, MissionTaskWorkReportRow,
                         ProjectMissionLinkRow, ProjectRow,
                         ProjectTaskLinkRow, WorkspaceRow)


def test_single_column_primary_key_references_have_executed_audit_coverage():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    try:
        Base.metadata.create_all(engine)
        report = audit_module.audit(engine)
    finally:
        engine.dispose()
    executed = {row["link"] for row in report["checks"] if row["status"] == "PASS"}
    expected = {
        f"{table.name}.{element.parent.name}->{element.column.table.name}.{element.column.name}"
        for table in Base.metadata.tables.values()
        if "workspace_id" in table.c and table.name != "security_audit_events"
        for constraint in table.foreign_key_constraints
        for element in constraint.elements
        if element.parent.name != "workspace_id" and element.column.primary_key
        and len(element.column.table.primary_key.columns) == 1
    }
    assert expected <= executed


def test_empty_current_schema_passes_and_mismatches_are_counted(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'integrity.db'}")
    Base.metadata.create_all(engine)
    clean = audit_module.audit(engine)
    assert clean["overall"] == "PASS"
    assert all(row["status"] == "PASS" for row in clean["checks"])
    with Session(engine) as session:
        first, second = WorkspaceRow(name="First", blueprint_id="blank"), WorkspaceRow(name="Second", blueprint_id="blank")
        session.add_all([first, second]); session.flush()
        conv = ConversationRow(workspace_id=first.id, owner_principal_id="test", request_key=str(uuid4()), title="Test")
        session.add(conv); session.flush()
        session.add_all([
            ConversationMessageRow(workspace_id=second.id, conversation_id=conv.id,
                                   request_key=str(uuid4()), sequence=1, author_principal_id="test", content="private"),
            ConversationMessageRow(workspace_id=first.id, conversation_id=str(uuid4()),
                                   request_key=str(uuid4()), sequence=2, author_principal_id="test", content="payload-secret-marker"),
        ])
        session.commit()
    report = audit_module.audit(engine)
    target = next(row for row in report["checks"] if row["link"] == "conversation_messages.conversation_id->conversations.id")
    assert report["overall"] == "FAIL"
    assert target["orphan_count"] == 1 and target["cross_workspace_count"] == 1
    assert "private" not in str(report) and "payload-secret-marker" not in str(report)
    engine.dispose()


def test_missing_requested_workspace_is_counted_as_a_target_claim():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(SecurityAuditRow(request_id=str(uuid4()), workspace_id="missing-workspace-marker",
            action="denied", route="/api/workspaces/{}", method="GET", status_code=403, created_at=1))
        session.commit()

    report = audit_module.audit(engine)
    assert report["overall"] == "PASS"
    assert report["target_claims"] == [{"link": "security_audit_events.workspace_id->workspaces.id",
        "status": "PASS", "absent_target_count": 1}]
    assert "missing-workspace-marker" not in str(report)
    engine.dispose()


def test_qa_receipt_payload_audit_checks_identity_and_canonical_bytes():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    receipt = {"run_id": "receipt-marker", "workspace_id": "workspace-marker", "mission_id": "mission-marker",
        "task_id": "task-marker", "execution_id": "execution-marker", "attestation": {"key_id": "signer-marker"}}
    body = _canonical(receipt)
    with Session(engine) as session:
        session.add(WorkspaceRow(id=receipt["workspace_id"], name="Fixture", blueprint_id="blank"))
        session.add(TaskQAReceiptRow(**{key: value for key, value in receipt.items() if key != "attestation"},
            signer_key_id=receipt["attestation"]["key_id"], receipt_sha256=hashlib.sha256(body).hexdigest(),
            receipt_json=body.decode(), result_state="functional_qa_blocked", functional_tests="not_run"))
        session.commit()

    link = "task_qa_trusted_receipts->stored_canonical_payload"
    clean = audit_module.audit(engine)
    assert next(row for row in clean["checks"] if row["link"] == link)["status"] == "PASS"
    for attribute, value in (("receipt_json", body.decode() + " "), ("task_id", "changed-task-marker")):
        with Session(engine) as session:
            stored = session.get(TaskQAReceiptRow, receipt["run_id"])
            original = getattr(stored, attribute)
            setattr(stored, attribute, value)
            session.commit()
        invalid = audit_module.audit(engine)
        assert next(row for row in invalid["checks"] if row["link"] == link) == {
            "link": link, "status": "FAIL", "payload_mismatch_count": 1}
        assert "receipt-marker" not in str(invalid) and value not in str(invalid)
        with Session(engine) as session:
            setattr(session.get(TaskQAReceiptRow, receipt["run_id"]), attribute, original)
            session.commit()
    engine.dispose()


def test_missing_tables_are_not_called_clean(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    WorkspaceRow.__table__.create(engine)
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE model_runs (id VARCHAR(36) PRIMARY KEY, workspace_id VARCHAR(36) NOT NULL)"))
        connection.execute(text("CREATE TABLE model_price_revisions (id VARCHAR(36) PRIMARY KEY, workspace_id VARCHAR(36) NOT NULL)"))
    result = audit_module.audit(engine)
    assert result["overall"] == "PARTIAL"
    assert any(row["status"] == "NOT_RUN" for row in result["checks"])
    assert any(row.get("reason") == "COLUMN_NOT_INSTALLED" for row in result["checks"])
    engine.dispose()


def test_duplicate_audit_counts_groups_without_returning_keys(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'duplicates.db'}")
    WorkspaceRow.__table__.create(engine)
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE model_connections (id VARCHAR(36) PRIMARY KEY, workspace_id VARCHAR(36), request_key VARCHAR(36))"))
        connection.execute(text("INSERT INTO model_connections (id, workspace_id, request_key) VALUES (:id, :wid, :key)"),
            [{"id": str(uuid4()), "wid": "private-workspace-marker", "key": "private-request-marker"},
             {"id": str(uuid4()), "wid": "private-workspace-marker", "key": "private-request-marker"}])
    result = audit_module.audit(engine)
    duplicate = next(row for row in result["duplicate_checks"] if row["constraint"] ==
                     "model_connections.uq_model_connection_request")
    assert duplicate == {"constraint": "model_connections.uq_model_connection_request",
                         "status": "FAIL", "duplicate_group_count": 1}
    assert result["overall"] == "FAIL"
    assert "private-request-marker" not in str(result)
    engine.dispose()


def test_task_return_audit_detects_parent_task_scope_mismatch(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'return-scope.db'}")
    Base.metadata.create_all(engine)
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO mission_task_delegation_returns "
            "(collaboration_id, workspace_id, mission_id, parent_task_id, child_task_id, "
            "child_owner_agent_id, child_review_version, evidence_ref_id, evidence_sha256, "
            "receipt_sha256, created_at) VALUES "
            "('return-one', 'workspace-one', 'mission-one', 'parent-one', 'child-one', "
            "'agent-one', 1, 'evidence-one', :sha, :sha, CURRENT_TIMESTAMP)"),
            {"sha": "a" * 64})
        connection.execute(text("INSERT INTO mission_task_consultations "
            "(id, task_id, collaboration_id, delegation_return_id, workspace_id, "
            "mission_id, state, created_at) VALUES "
            "('consult-one', 'other-parent', 'request-one', 'return-one', "
            "'workspace-one', 'mission-one', 'waiting', CURRENT_TIMESTAMP)"))
    report = audit_module.audit(engine)
    target = next(row for row in report["checks"] if row["link"] ==
        "mission_task_consultations.delegation_return_id->mission_task_delegation_returns.collaboration_id")
    assert target["scope_mismatch_count"] == 1
    assert target["cross_workspace_count"] == 0
    assert target["status"] == "FAIL"
    engine.dispose()


def test_task_dependency_audit_detects_cross_mission_link_in_same_workspace(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'task-mission.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        workspace = WorkspaceRow(name="Workspace", blueprint_id="blank")
        session.add(workspace)
        session.flush()
        first = MissionTaskRow(workspace_id=workspace.id, mission_id="mission-one",
            task_key="first", title="First", expected_result="First result")
        second = MissionTaskRow(workspace_id=workspace.id, mission_id="mission-two",
            task_key="second", title="Second", expected_result="Second result")
        session.add_all([first, second])
        session.flush()
        session.add(MissionTaskDependencyRow(workspace_id=workspace.id,
            mission_id="mission-one", task_id=first.id, prerequisite_id=second.id))
        session.commit()
    report = audit_module.audit(engine)
    prerequisite = next(row for row in report["checks"] if row["link"] ==
        "mission_task_dependencies.prerequisite_id->mission_tasks.id")
    own_task = next(row for row in report["checks"] if row["link"] ==
        "mission_task_dependencies.task_id->mission_tasks.id")
    assert prerequisite["orphan_count"] == prerequisite["cross_workspace_count"] == 0
    assert prerequisite["scope_mismatch_count"] == 1 and prerequisite["status"] == "FAIL"
    assert own_task["scope_mismatch_count"] == 0
    assert "mission-one" not in str(report) and "mission-two" not in str(report)
    engine.dispose()


def test_history_audit_rejects_nonnull_mission_claim_on_standalone_task_but_accepts_absent_claim(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'optional-history.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        workspace = WorkspaceRow(name='Synthetic workspace', blueprint_id='blank')
        session.add(workspace); session.flush()
        mission = MissionRow(workspace_id=workspace.id, objective='Synthetic unrelated Mission')
        session.add(mission); session.flush()
        task = MissionTaskRow(workspace_id=workspace.id, task_key='human', title='Human task',
                              expected_result='Human evidence', owner_principal_id='fixture-human')
        session.add(task); session.flush()
        event = MissionTaskEventRow(workspace_id=workspace.id, task_id=task.id, mission_id=mission.id,
                                    to_state='pending', version=1, event_kind='fixture_recorded')
        session.add(event); session.commit()
        event_id = event.id
    report = audit_module.audit(engine)
    target = next(row for row in report['checks'] if row['link'] == 'mission_task_events.task_id->mission_tasks.id')
    assert target['orphan_count'] == target['cross_workspace_count'] == 0
    assert target['scope_mismatch_count'] == 1 and target['status'] == 'FAIL'
    with engine.begin() as connection:
        connection.execute(text('UPDATE mission_task_events SET mission_id=NULL WHERE id=:id'), {'id': event_id})
    assert audit_module.audit(engine)['overall'] == 'PASS'
    engine.dispose()


def test_work_report_audit_detects_wrong_plan_and_foreign_attachment(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'work-reports.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        first = WorkspaceRow(name="First", blueprint_id="blank")
        second = WorkspaceRow(name="Second", blueprint_id="blank")
        session.add_all([first, second])
        session.flush()
        mission = MissionRow(workspace_id=first.id, objective="Check work report scope")
        session.add(mission)
        session.flush()
        task = MissionTaskRow(workspace_id=first.id, mission_id=mission.id, plan_sha256="a" * 64,
                              task_key="check", title="Check report", expected_result="Evidence in scope")
        content = b"Synthetic local observation"
        artifact = ManagedArtifactRow(workspace_id=second.id, owner_principal_id="test", request_key=str(uuid4()),
                                      filename="report.txt", media_type="text/plain", visibility="workspace",
                                      size_bytes=len(content), sha256=hashlib.sha256(content).hexdigest(), content=content)
        session.add_all([task, artifact])
        session.flush()
        session.add(MissionTaskWorkReportRow(workspace_id=first.id, mission_id=mission.id, task_id=task.id,
                     submitted_by="test", request_key=str(uuid4()), plan_sha256="b" * 64, task_version=1,
                     kind="reproduction", summary="Fixture marker", artifact_id=artifact.id, artifact_sha256=artifact.sha256))
        session.commit()
    result = audit_module.audit(engine)
    checks = {row["link"]: row for row in result["checks"]}
    assert checks["mission_task_work_reports.task_id->mission_tasks.id"]["scope_mismatch_count"] == 1
    assert checks["mission_task_work_reports.artifact_id->managed_artifacts.id"]["cross_workspace_count"] == 1
    assert result["overall"] == "FAIL" and "Fixture marker" not in str(result)
    engine.dispose()


def test_goal_and_project_links_detect_cross_workspace_and_orphan_without_data_leak(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'new-links.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        first = WorkspaceRow(name="First", blueprint_id="blank")
        second = WorkspaceRow(name="Second", blueprint_id="blank")
        session.add_all([first, second])
        session.flush()
        goal = GoalRow(workspace_id=first.id, request_key=str(uuid4()), request_digest="a" * 64,
                       owner_principal_id="owner", title="Private goal marker", metric_name="Count",
                       metric_unit="items", baseline_value=Decimal("0"), target_value=Decimal("2"),
                       direction="increase", horizon_on=date(2030, 1, 1))
        project = ProjectRow(workspace_id=first.id, request_key=str(uuid4()),
                             request_digest="b" * 64, name="Private project marker")
        session.add_all([goal, project])
        session.flush()
        session.add(GoalObservationRow(workspace_id=second.id, goal_id=goal.id,
                    request_key=str(uuid4()), request_digest="c" * 64,
                    measured_value=Decimal("1"), evidence_note="Private evidence marker",
                    recorded_by="owner"))
        session.add(ProjectTaskLinkRow(workspace_id=second.id, project_id=project.id,
                                       task_id=str(uuid4())))
        session.add(ProjectMissionLinkRow(workspace_id=second.id, project_id=project.id,
                                          mission_id=str(uuid4())))
        session.commit()
    report = audit_module.audit(engine)
    links = {row["link"]: row for row in report["checks"]}
    assert report["overall"] == "FAIL"
    assert links["goal_observations.goal_id->workspace_goals.id"]["cross_workspace_count"] == 1
    assert links["project_task_links.project_id->projects.id"]["cross_workspace_count"] == 1
    assert links["project_task_links.task_id->mission_tasks.id"]["orphan_count"] == 1
    assert links["project_mission_links.project_id->projects.id"]["cross_workspace_count"] == 1
    assert links["project_mission_links.mission_id->missions.id"]["orphan_count"] == 1
    assert "Private goal marker" not in str(report)
    assert "Private project marker" not in str(report)
    assert "Private evidence marker" not in str(report)
    engine.dispose()


def test_run_grant_unknown_close_and_qa_receipt_scope_are_audited(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'runtime-links.db'}")
    WorkspaceRow.__table__.create(engine)
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE tool_grants (id TEXT PRIMARY KEY, workspace_id TEXT NOT NULL)"))
        connection.execute(text("CREATE TABLE model_runs (id TEXT PRIMARY KEY, workspace_id TEXT NOT NULL, "
                                "tool_grant_id TEXT)"))
        connection.execute(text("CREATE TABLE model_unknown_closures (run_id TEXT PRIMARY KEY, "
                                "workspace_id TEXT NOT NULL)"))
        connection.execute(text("CREATE TABLE task_qa_trusted_receipts (run_id TEXT PRIMARY KEY, "
                                "workspace_id TEXT NOT NULL, mission_id TEXT, task_id TEXT, execution_id TEXT)"))
        connection.execute(text("CREATE TABLE task_qa_jobs (job_id TEXT PRIMARY KEY, "
                                "workspace_id TEXT NOT NULL, receipt_run_id TEXT, "
                                "mission_id TEXT, task_id TEXT, execution_id TEXT)"))
        connection.execute(text("INSERT INTO tool_grants VALUES ('grant-private-marker', 'first')"))
        connection.execute(text("INSERT INTO model_runs VALUES ('run-private-marker', 'second', 'grant-private-marker')"))
        connection.execute(text("INSERT INTO model_unknown_closures VALUES ('run-private-marker', 'first')"))
        connection.execute(text("INSERT INTO task_qa_trusted_receipts VALUES "
                                "('receipt-private-marker', 'first', 'mission', 'task', 'execution')"))
        connection.execute(text("INSERT INTO task_qa_jobs VALUES "
                                "('job-private-marker', 'second', 'receipt-private-marker', 'mission', 'task', 'execution')"))
    report = audit_module.audit(engine)
    links = {row["link"]: row for row in report["checks"]}
    for label in ("model_runs.tool_grant_id->tool_grants.id",
                  "model_unknown_closures.run_id->model_runs.id",
                  "task_qa_jobs.receipt_run_id->task_qa_trusted_receipts.run_id"):
        assert links[label]["status"] == "FAIL"
        assert links[label]["cross_workspace_count"] == 1
    assert "private-marker" not in str(report)
    engine.dispose()


def test_static_qa_audit_checks_mission_and_worktree_against_the_execution(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'qa-binding.db'}")
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE mission_executions (id TEXT PRIMARY KEY, workspace_id TEXT, mission_id TEXT, worktree_id TEXT)"
        )
        connection.exec_driver_sql(
            "CREATE TABLE qa_static_audits (execution_id TEXT PRIMARY KEY, workspace_id TEXT, mission_id TEXT, worktree_id TEXT)"
        )
        connection.exec_driver_sql(
            "INSERT INTO mission_executions VALUES ('exec1','workspace','mission1','tree1'),"
            "('exec2','workspace','mission2','tree2'),('exec3','workspace','mission3','tree3')"
        )
        connection.exec_driver_sql(
            "INSERT INTO qa_static_audits VALUES ('exec1','workspace','mission2','tree1'),"
            "('exec2','workspace','mission2','tree3'),('exec3','workspace','mission3','tree3')"
        )
    target = next(row for row in audit_module.audit(engine)["checks"]
                  if row["link"] == "qa_static_audits.execution_id->mission_executions.id")
    assert target["orphan_count"] == target["cross_workspace_count"] == 0
    assert target["scope_mismatch_count"] == 2
    assert target["status"] == "FAIL"
    engine.dispose()


def test_collaboration_audit_checks_optional_parent_mission_and_actor(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'collaboration.db'}")
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE collaboration_requests (id TEXT PRIMARY KEY, workspace_id TEXT, mission_id TEXT, "
            "parent_id TEXT, from_agent_id TEXT, to_agent_id TEXT)"
        )
        connection.exec_driver_sql(
            "INSERT INTO collaboration_requests VALUES "
            "('root','ws',NULL,NULL,'agent-a','agent-b'),"
            "('valid','ws',NULL,'root','agent-b','agent-c'),"
            "('different-mission','ws','mission','root','agent-b','agent-c'),"
            "('different-actor','ws',NULL,'root','agent-a','agent-c')"
        )
    row = next(check for check in audit_module.audit(engine)["checks"]
               if check["link"] == "collaboration_requests.parent_id->collaboration_requests.id")
    assert row["orphan_count"] == row["cross_workspace_count"] == 0
    assert row["scope_mismatch_count"] == 2
    assert row["status"] == "FAIL"
    engine.dispose()


def test_active_skill_audit_checks_slug_and_allows_inactive_pointer(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'active-skill.db'}")
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE skill_revisions (id TEXT PRIMARY KEY, workspace_id TEXT, slug TEXT)"
        )
        connection.exec_driver_sql(
            "CREATE TABLE active_skills (workspace_id TEXT, slug TEXT, revision_id TEXT)"
        )
        connection.exec_driver_sql("INSERT INTO skill_revisions VALUES ('revision','workspace','valid')")
        connection.exec_driver_sql(
            "INSERT INTO active_skills VALUES "
            "('workspace','valid','revision'),('workspace','wrong-slug','revision'),('workspace','inactive',NULL)"
        )
    row = next(check for check in audit_module.audit(engine)["checks"]
               if check["link"] == "active_skills.revision_id->skill_revisions.id")
    assert row["orphan_count"] == row["cross_workspace_count"] == 0
    assert row["scope_mismatch_count"] == 1
    assert row["status"] == "FAIL"
    engine.dispose()


def test_qa_receipt_audit_detects_wrong_scope_and_review_binding(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'qa-receipt.db'}")
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE task_qa_trusted_receipts (run_id TEXT PRIMARY KEY, workspace_id TEXT, "
            "mission_id TEXT, task_id TEXT, execution_id TEXT)"
        )
        connection.exec_driver_sql(
            "CREATE TABLE task_qa_jobs (job_id TEXT PRIMARY KEY, workspace_id TEXT, "
            "mission_id TEXT, task_id TEXT, execution_id TEXT, receipt_run_id TEXT)"
        )
        connection.exec_driver_sql(
            "CREATE TABLE task_qa_reviews (job_id TEXT PRIMARY KEY, receipt_run_id TEXT)"
        )
        connection.exec_driver_sql(
            "INSERT INTO task_qa_trusted_receipts VALUES ('receipt','ws','mission','task','execution')"
        )
        connection.exec_driver_sql(
            "INSERT INTO task_qa_jobs VALUES ('job','ws','different-mission','task','execution','receipt'),"
            "('pending','ws','mission','other-task','execution',NULL)"
        )
        connection.exec_driver_sql(
            "INSERT INTO task_qa_reviews VALUES ('job','wrong-receipt'),('pending','receipt')"
        )
    rows = {row["link"]: row for row in audit_module.audit(engine)["checks"]}
    expected = {
        "task_qa_jobs.receipt_run_id->task_qa_trusted_receipts.run_id": 1,
        "task_qa_reviews.job_id->task_qa_jobs.job_id": 2,
    }
    for name, count in expected.items():
        row = rows[name]
        assert row["orphan_count"] == row["cross_workspace_count"] == 0
        assert row["scope_mismatch_count"] == count
        assert row["status"] == "FAIL"
    engine.dispose()


def test_composite_scope_checks_match_the_entire_key():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE identity_policy_revisions (workspace_id TEXT, version INTEGER)"
        )
        connection.exec_driver_sql(
            "CREATE TABLE identity_managed_memberships (workspace_id TEXT, policy_version INTEGER)"
        )
        connection.exec_driver_sql(
            "INSERT INTO identity_policy_revisions VALUES ('first', 1), ('second', 1), ('second', 2)"
        )
        connection.exec_driver_sql(
            "INSERT INTO identity_managed_memberships VALUES ('first', 1), ('first', 2), ('first', NULL)"
        )
    checks = audit_module.audit(engine)["checks"]
    label = "identity_managed_memberships.(workspace_id,policy_version)->identity_policy_revisions.(workspace_id,version)"
    assert next(row for row in checks if row["link"] == label)["scope_mismatch_count"] == 1
    engine.dispose()
