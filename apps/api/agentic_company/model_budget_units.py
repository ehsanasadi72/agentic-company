"""Units used by the model ledger. All stored amounts are integer millionths."""
from typing import Literal

BudgetUnit = Literal["USD", "codex_credit"]
USD: BudgetUnit = "USD"
CODEX_CREDIT: BudgetUnit = "codex_credit"


def budget_unit(credit_amount: int | None) -> BudgetUnit:
    return USD if credit_amount is None else CODEX_CREDIT


def budget_fields(unit: BudgetUnit) -> tuple[str, str, str]:
    if unit == CODEX_CREDIT:
        return "limit_microcredits", "reserved_microcredits", "spent_microcredits"
    return "limit_microusd", "reserved_microusd", "spent_microusd"
