"""Execute at most one conditional write, then read the target's evidence."""
from datetime import timedelta

from sqlalchemy import select, update

from agentic_company.draft_label_target import DraftTarget
from agentic_company.external_target_contract import DraftSummaryTarget
from agentic_company.external_operation_models import ExternalOperationRow, utcnow
from agentic_company.external_operations import MAX_READBACKS, OperationError, verify_approval, verify_scope
from agentic_company.provider_egress import ProviderEgressError

SEND_WINDOW = timedelta(seconds=45)


def _set_state(row, state, code=None, *, next_check=None):
    row.state, row.error_code = state, code
    row.next_check_at = next_check
    row.version += 1


def _target(row):
    if row.tool_key == "draft.label.set":
        target = DraftTarget.provisioned(row)
    elif row.tool_key == "draft.summary.set":
        target = DraftSummaryTarget.provisioned(row)
    else:
        raise OperationError("EXTERNAL_EFFECT_UNSUPPORTED")
    if target is None:
        raise OperationError("STAGING_CREDENTIAL_UNAVAILABLE")
    return target


def _readback(session, row, *, now, auto_check=None):
    row.reconcile_attempts += 1
    try:
        verify_scope(session, row)
        target = _target(row)
        row.applied_revision, row.observed_revision, row.receipt_sha256 = target.verify(row)
    except (ProviderEgressError, OperationError):
        _set_state(row, "unknown", "EXTERNAL_OUTCOME_UNKNOWN", next_check=auto_check)
    else:
        row.observed_at = now()
        _set_state(row, "verified")


def recover_one(factory, *, now=utcnow):
    """An expired send can only be checked using GET, including after restart."""
    with factory.begin() as session:
        row = session.scalar(select(ExternalOperationRow).where(
            ExternalOperationRow.state.in_(("dispatching", "unknown")),
            ExternalOperationRow.next_check_at <= now(),
            ExternalOperationRow.reconcile_attempts < MAX_READBACKS)
            .order_by(ExternalOperationRow.next_check_at, ExternalOperationRow.id)
            .limit(1).with_for_update(skip_locked=True))
        if row is None:
            return False
        _readback(session, row, now=now)
        return True


def process_one(factory, *, secured, now=utcnow):
    if recover_one(factory, now=now):
        return True
    with factory.begin() as session:
        row = session.scalar(select(ExternalOperationRow).where(ExternalOperationRow.state == "queued")
            .order_by(ExternalOperationRow.created_at, ExternalOperationRow.id)
            .limit(1).with_for_update(skip_locked=True))
        if row is None:
            return False
        try:
            verify_approval(session, row, secured=secured, now=now())
            target = _target(row)
            before = target.read()
            if before.revision != row.expected_revision:
                raise OperationError("DRAFT_REVISION_CHANGED")
            if row.tool_key == "draft.summary.set":
                if before.summary == row.label:
                    raise OperationError("DRAFT_SUMMARY_ALREADY_MATCHES")
            elif before.label == row.label:
                raise OperationError("DRAFT_LABEL_ALREADY_MATCHES")
            # Revalidate the approved authority after the bounded network read.
            verify_approval(session, row, secured=secured, now=now())
        except OperationError as error:
            _set_state(row, "blocked", str(error))
            return True
        except ProviderEgressError:
            _set_state(row, "blocked", "DRAFT_PREFLIGHT_UNAVAILABLE")
            return True
        operation_id, revision, label = row.id, row.expected_revision, row.label
        started_at, version = now(), row.version + 1
        claimed = session.execute(update(ExternalOperationRow).where(
            ExternalOperationRow.id == operation_id,
            ExternalOperationRow.state == "queued", ExternalOperationRow.version == row.version)
            .values(state="dispatching", error_code=None, started_at=started_at, version=version,
                    next_check_at=started_at + SEND_WINDOW))
        if claimed.rowcount != 1:
            return True
    with factory.begin() as session:
        row = session.scalar(select(ExternalOperationRow).where(ExternalOperationRow.id == operation_id,
            ExternalOperationRow.state == "dispatching", ExternalOperationRow.version == version,
            ExternalOperationRow.next_check_at > now())
            .with_for_update())
        if row is None:
            return True
        try:
            verify_approval(session, row, secured=secured, now=now())
            target = _target(row)
        except OperationError as error:
            _set_state(row, "blocked", str(error))
            return True
        # The committed dispatch marker survives rollback. The row lock keeps
        # another executor from reconciling while this request is in progress.
        try:
            target.apply(operation_id, revision, label)
        except ProviderEgressError as error:
            if not error.outcome_unknown:
                _set_state(row, "blocked", "EXTERNAL_WRITE_NOT_SENT")
                return True
        _readback(session, row, now=now, auto_check=now() + SEND_WINDOW)
    return True
