"""Identifier-free operational counts; no external metrics dependency."""
from sqlalchemy import and_, func, select

from agentic_company.db import ModelBudgetReservationRow, ModelRunRow


def reservation_health(session) -> dict:
    run = ModelRunRow
    reservation = ModelBudgetReservationRow
    scope = and_(reservation.workspace_id == run.workspace_id, reservation.run_id == run.id)
    # A missing reservation is distinct from an unsettled reservation.
    missing = session.scalar(select(func.count()).select_from(run)
        .outerjoin(reservation, scope).where(run.state.in_(("queued", "dispatching", "unknown")),
                                           reservation.id.is_(None)))
    reserved = session.scalar(select(func.count()).select_from(reservation)
        .where(reservation.state == "reserved"))
    terminal_reserved = session.scalar(select(func.count()).select_from(run)
        .join(reservation, scope).where(run.state.in_(("completed", "cancelled", "paused")),
                                      reservation.state == "reserved"))
    return {"outstanding": int(reserved or 0), "active_missing_reservation": int(missing or 0),
            "terminal_with_reservation": int(terminal_reserved or 0)}
