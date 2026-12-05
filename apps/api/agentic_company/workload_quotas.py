"""Bounded reservation admission shared by every native model Run.

The caller holds the Workspace budget row lock before using this check.
Unresolved reservations (including unknown outcomes) consume a slot until
the authoritative settlement transaction releases it. No provider dispatch,
permission change or cancellation is performed here.
"""
from sqlalchemy import func, select

from agentic_company.db import ModelBudgetReservationRow

# One installation-wide policy, not user-editable or inferred from money.
MAX_OUTSTANDING_MODEL_RESERVATIONS = 64


def outstanding_model_reservations(session, workspace_id: str) -> int:
    return int(session.scalar(select(func.count()).select_from(ModelBudgetReservationRow)
        .where(ModelBudgetReservationRow.workspace_id == workspace_id,
               ModelBudgetReservationRow.state == "reserved")) or 0)


def model_admission_available(session, workspace_id: str) -> bool:
    return outstanding_model_reservations(session, workspace_id) < MAX_OUTSTANDING_MODEL_RESERVATIONS
