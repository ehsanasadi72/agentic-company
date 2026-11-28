"""Verify that the database schema matches the current application models."""

from __future__ import annotations

import os
from agentic_company.secrets import database_url as resolve_database_url

from sqlalchemy import MetaData, String, create_engine, inspect

from agentic_company.db import Base
from agentic_company import security_models  # noqa: F401
from agentic_company.task_qa_flow import TaskQAJobRow, TaskQAReviewRow  # noqa: F401
from agentic_company.task_qa_registry import TaskQARecipeRow, TaskQAReceiptRow  # noqa: F401
from agentic_company.tool_models import ToolGrantRow, ToolInvocationRow  # noqa: F401
from agentic_company.run_events import ModelRunStateEventRow  # noqa: F401
from agentic_company.model_unknown_close import ModelUnknownCloseRow  # noqa: F401
from agentic_company.plan_revisions import PlanRevisionRow  # noqa: F401
from agentic_company.process_improvement_models import ProcessImprovementRow  # noqa: F401

def verify_schema(engine, *, metadata: MetaData | None = None) -> int:
    inspector = inspect(engine)
    tables = (Base.metadata if metadata is None else metadata).tables
    actual = set(inspector.get_table_names()) - {"alembic_version", "checkpoints", "checkpoint_blobs", "checkpoint_writes", "checkpoint_migrations"}
    expected = set(tables)
    if actual != expected:
        raise RuntimeError("Database tables differ from packaged metadata")
    for name, table in tables.items():
        columns = {column["name"]: column for column in inspector.get_columns(name)}
        if set(columns) != set(table.columns.keys()):
            raise RuntimeError(f"Database columns differ from packaged metadata: {name}")
        for column in table.columns:
            if isinstance(column.type, String) and column.type.length is not None:
                actual_type = columns[column.name]["type"]
                if not isinstance(actual_type, String) or actual_type.length != column.type.length:
                    raise RuntimeError(f"Database column length differs from packaged metadata: {name}.{column.name}")
    return len(expected)


def main() -> None:
    engine = create_engine(resolve_database_url(), pool_pre_ping=True)
    try:
        print(f"Schema matches application metadata: {verify_schema(engine)} tables")
    finally:
        engine.dispose()

if __name__ == "__main__":
    main()
