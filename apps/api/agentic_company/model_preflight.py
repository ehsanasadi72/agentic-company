"""An explicit, bounded paid-provider probe; never includes workspace/source data."""

import argparse
from datetime import datetime, timezone
import json
import os
from typing import Literal

from pydantic import BaseModel, ConfigDict

from agentic_company.model_endpoint import endpoint_options
from agentic_company.secrets import read_secret

PREFIXES = {"planner": "AGENTIC_COMPANY_PLANNER", "advisor": "AGENTIC_COMPANY_COLLAB", "patch": "AGENTIC_COMPANY_PATCH"}


class ProbeReply(BaseModel):
    model_config = ConfigDict(extra="forbid")
    marker: Literal["agentic-company-probe"]


def probe(kind: str) -> dict:
    prefix = PREFIXES[kind]
    report = {"format": 1, "kind": kind, "checked_at": datetime.now(timezone.utc).isoformat(),
              "status": "BLOCKED", "error_code": None, "release_ready": False,
              "workspace_data_sent": False, "full_model_uat": False}
    try:
        key, name = read_secret(prefix + "_API_KEY"), os.getenv(prefix + "_MODEL", "")
        if not name or not key or key in {"NOT_CONFIGURED", "REPLACE_ME"}:
            report["error_code"] = "MODEL_NOT_CONFIGURED"
            return report
        from langchain_openai import ChatOpenAI
        model = ChatOpenAI(model=name, api_key=key, timeout=20, max_retries=0,
                           max_tokens=128, **endpoint_options(prefix))
        result = model.with_structured_output(ProbeReply, method="json_schema").invoke([
            ("system", "Return the requested structured marker only. No tools or external operations are available."),
            ("human", "Return marker agentic-company-probe."),
        ])
        ProbeReply.model_validate(result)
        report["status"] = "PROBE_PASS"
    except Exception:
        # SDK/transport exceptions can contain URLs, headers and credentials.
        report["error_code"] = "MODEL_PROBE_FAILED"
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kind", required=True, choices=PREFIXES)
    parser.add_argument("--confirm", required=True, choices=["SEND_MODEL_PROBE"])
    args = parser.parse_args()
    result = probe(args.kind)
    print(json.dumps(result))
    return 0 if result["status"] == "PROBE_PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
