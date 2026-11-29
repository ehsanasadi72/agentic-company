from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from agentic_company.db import MissionPlanningJobRow
from agentic_company.main import create_app
from agentic_company.runtime_work_status import work_status


def test_stalled_leases_use_active_state_and_deadline(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'lease-audit.db'}")
    now = datetime(2026, 11, 24, tzinfo=timezone.utc)
    with TestClient(app) as client:
        wid = client.post("/api/workspaces", json={"name":"Lease audit", "description":"",
                          "blueprint_id":"autonomous-company"}).json()["id"]
        jobs = []
        for state, deadline in [
            ("running", now - timedelta(seconds=13)), ("running", None),
            ("running", now + timedelta(seconds=13)), ("completed", now - timedelta(seconds=100)),
        ]:
            mission = client.post(f"/api/workspaces/{wid}/missions", json={"objective":"Test lease monitoring"}).json()
            jobs.append(MissionPlanningJobRow(mission_id=mission["id"], workspace_id=wid,
                                             state=state, lease_until=deadline))
    with app.state.security.factory() as session:
        session.add_all(jobs)
        session.flush()
        assert work_status(session, now)["stalled_leases"] == [
            {"kind":"mission_planning", "expired_count":1, "missing_count":1, "oldest_overdue_seconds":13},
        ]
        jobs[0].state = jobs[1].state = "interrupted"
        assert work_status(session, now)["stalled_leases"] == []
