#!/usr/bin/env python3
"""Bounded Local API acceptance; defaults to read-only preflight, never retries writes."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from uuid import UUID, uuid4

ROOT = Path(__file__).resolve().parents[1]
MAX_RESPONSE_BYTES = 1_000_000


class AcceptanceError(Exception):
    """Only stable, locally defined codes may reach the evidence or terminal."""


def identifier(value: str) -> str:
    try:
        return str(UUID(value))
    except (ValueError, AttributeError, TypeError):
        raise AcceptanceError("INVALID_ID") from None


def local_origin(value: str) -> str:
    try:
        url = urlsplit(value)
        if (url.scheme != "http" or url.hostname not in {"127.0.0.1", "::1"}
                or url.username is not None or url.password is not None
                or url.path not in {"", "/"} or url.query or url.fragment
                or not 1 <= (url.port or 80) <= 65535):
            raise ValueError()
    except ValueError:
        raise AcceptanceError("LOOPBACK_HTTP_REQUIRED") from None
    return value.rstrip("/")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class LocalApi:
    def __init__(self, origin: str, *, timeout: int = 10):
        self.origin = local_origin(origin)
        self.timeout = timeout
        # Local mode only: no environment proxies, credentials or browser cookies.
        self.opener = build_opener(ProxyHandler({}), NoRedirect())

    def request(self, method: str, path: str, body: dict | None = None):
        payload = json.dumps(body).encode("utf-8") if body is not None else None
        request = Request(self.origin + path, data=payload, method=method,
                          headers={"Content-Type": "application/json"})
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                raw = response.read(MAX_RESPONSE_BYTES + 1)
                if len(raw) > MAX_RESPONSE_BYTES:
                    raise AcceptanceError("API_RESPONSE_TOO_LARGE")
                return json.loads(raw) if raw else None
        except HTTPError as error:
            raise AcceptanceError(f"API_HTTP_{error.code}") from None
        except (URLError, OSError, TimeoutError):
            # The server may have committed a mutation: no retry or cancellation.
            raise AcceptanceError("API_OUTCOME_UNKNOWN") from None
        except (ValueError, UnicodeError):
            raise AcceptanceError("API_RESPONSE_INVALID") from None


class Journal:
    def __init__(self, path: Path, report: dict):
        if any(parent.is_symlink() for parent in (path.parent, *path.parent.parents)):
            raise AcceptanceError("ARTIFACT_DIRECTORY_INVALID")
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        self.path = path
        self.stream = os.fdopen(descriptor, "w", encoding="utf-8")
        self.report = report
        self.append({"event": "started", **report})

    def append(self, event: dict):
        self.stream.write(json.dumps(event, sort_keys=True) + "\n")
        self.stream.flush()
        os.fsync(self.stream.fileno())

    def close(self):
        self.stream.close()


def preflight(api, workspace_id: str, conversation_id: str) -> dict:
    base = f"/api/workspaces/{workspace_id}/conversations/{conversation_id}"
    conversation = api.request("GET", base)
    messages = api.request("GET", base + "/messages?limit=1")
    turns = api.request("GET", base + "/turns?limit=1")
    ready = api.request("GET", base + "/readiness")
    reasons = []
    if conversation.get("visibility") != "private":
        reasons.append("PRIVATE_CONVERSATION_REQUIRED")
    if messages.get("items") or turns.get("items"):
        reasons.append("EMPTY_CONVERSATION_REQUIRED")
    if not ready.get("details_available"):
        reasons.append("LOCAL_ADMIN_REQUIRED")
    else:
        if ready.get("agent") != "enabled":
            reasons.append("AGENT_UNAVAILABLE")
        if ready.get("model") != "enabled":
            reasons.append("MODEL_UNAVAILABLE")
        if ready.get("connection") != "enabled":
            reasons.append("CONNECTION_UNAVAILABLE")
        if not ready.get("operator_attested_limits"):
            reasons.append("CAPACITY_NOT_CONFIGURED")
        if not ready.get("declared_pricing"):
            reasons.append("PRICE_NOT_CONFIGURED")
        if ready.get("budget") != "has_remaining_balance":
            reasons.append("BUDGET_UNAVAILABLE")
    if not ready.get("ready") and not reasons:
        reasons.append("ADMISSION_UNAVAILABLE")
    currency = ready.get("reservation_currency", "USD")
    field = "max_reservation_microcredits" if currency == "codex_credit" else "max_reservation_microusd"
    reservation = ready.get(field)
    if ready.get("ready") and (type(reservation) is not int or reservation < 1):
        reasons.append("RESERVATION_INVALID")
    return {"status": "BLOCKED" if reasons else "READY", "reasons": reasons,
            "reservation_currency": currency, field: reservation, "capacity_revision": ready.get("capacity_revision"),
            "price_revision": ready.get("price_revision")}


def settled_receipt(run: dict, expected_reservation: int, currency: str = "USD") -> dict:
    reservation = run.get("reservation") or {}
    tokens = [run.get("input_tokens_used"), run.get("output_tokens_used")]
    unit = "microcredits" if currency == "codex_credit" else "microusd"
    reserved_field, actual_field = f"reserved_{unit}", f"actual_{unit}"
    actual = reservation.get(actual_field)
    if (run.get("state") != "completed" or run.get("turn_state") != "completed"
            or any(type(value) is not int or value < 0 for value in tokens)
            or sum(tokens) == 0 or reservation.get("state") != "settled"
            or reservation.get("currency", "USD") != currency
            or reservation.get(reserved_field) != expected_reservation
            or type(actual) is not int or not 0 <= actual <= expected_reservation
            or run.get("unknown_close") is not None
            or reservation.get("source") != "administrator_declared_price"):
        raise AcceptanceError("USAGE_OR_SETTLEMENT_INVALID")
    return {"run_id": identifier(run["id"]), "input_tokens": tokens[0], "output_tokens": tokens[1],
            reserved_field: expected_reservation, actual_field: actual,
            "billing_verified": False}


class Acceptance:
    def __init__(self, api, workspace_id: str, conversation_id: str, journal: Journal,
                 *, max_total_microusd: int | None = None, max_total_microcredits: int | None = None,
                 no_answer: bool = False, wait_seconds: float = 90,
                 clock=time.monotonic, sleep=time.sleep):
        self.api, self.journal = api, journal
        self.workspace_id, self.conversation_id = identifier(workspace_id), identifier(conversation_id)
        self.workspace = f"/api/workspaces/{self.workspace_id}"
        self.base = self.workspace + f"/conversations/{self.conversation_id}"
        if max_total_microusd is not None and max_total_microcredits is not None:
            raise AcceptanceError("EXPLICIT_COST_CEILING_REQUIRED")
        self.currency = "USD" if max_total_microcredits is None else "codex_credit"
        self.unit = "microusd" if self.currency == "USD" else "microcredits"
        self.reservation_field = f"max_reservation_{self.unit}"
        self.max_total = max_total_microcredits if self.currency == "codex_credit" else max_total_microusd
        self.no_answer = no_answer
        self.wait_seconds, self.clock, self.sleep = wait_seconds, clock, sleep
        self.committed_maximum = 0
        self.message_ids: list[str] = []

    def write(self, method: str, path: str, body: dict | None = None):
        # Never journal prompts, references, response bodies or credentials.
        self.journal.append({"event": "write_intent", "method": method, "path": path,
                             "request_id": body.get("request_id") if body else None})
        result = self.api.request(method, path, body)
        self.journal.append({"event": "write_returned", "method": method, "path": path,
                             "id": identifier(result["id"]) if isinstance(result, dict) and result.get("id") else None,
                             "run_id": identifier(result["run_id"]) if isinstance(result, dict) and result.get("run_id") else None})
        return result

    def turn(self, prompt: str, expected: dict, selection: dict | None = None) -> tuple[dict, dict]:
        message = self.write("POST", self.base + "/messages",
                             {"request_id": str(uuid4()), "content": prompt})
        self.message_ids.append(identifier(message["id"]))
        # A concurrent writer must not add unrelated private text to this demo.
        # Messages inserted after our final message are excluded by server pinning.
        messages = self.api.request("GET", self.base + "/messages?limit=100")
        if messages.get("next_cursor") is not None or [row["id"] for row in messages["items"]] != self.message_ids:
            raise AcceptanceError("CONVERSATION_CHANGED")
        turn = self.write("POST", self.base + "/turns",
                         {"request_id": str(uuid4()), "message_id": identifier(message["id"])})
        tid = identifier(turn["id"])
        readiness = self.api.request("GET", self.base + "/readiness")
        if (not readiness.get("ready") or readiness.get("reservation_currency", "USD") != self.currency
                or any(readiness.get(key) != expected[key] for key in
                ("capacity_revision", "price_revision", self.reservation_field))):
            raise AcceptanceError("ADMISSION_CHANGED")
        amount = expected[self.reservation_field]
        if self.committed_maximum + amount > self.max_total:
            raise AcceptanceError("ACCEPTANCE_COST_CEILING")
        self.committed_maximum += amount
        payload = {"expected_capacity_revision": expected["capacity_revision"],
                   "expected_price_revision": expected["price_revision"],
                   f"confirm_max_reservation_{self.unit}": amount}
        if selection is not None:
            payload.update(selected_references=selection, confirm_reference_send=True)
        self.write("POST", self.base + f"/turns/{tid}/start", payload)
        deadline = self.clock() + self.wait_seconds
        previous_state = None
        while True:
            run = self.api.request("GET", self.base + f"/turns/{tid}/run")
            state = run.get("state")
            if state != previous_state:
                self.journal.append({"event": "run_observed", "run_id": identifier(run["id"]),
                                     "state": state if state in {"queued", "dispatching", "completed", "unknown", "blocked", "cancelled", "failed"}
                                     else "unexpected", "turn_id": tid})
                previous_state = state
            if state == "completed":
                break
            if state not in {"queued", "dispatching"}:
                raise AcceptanceError("RUN_" + (state.upper() if state in {"unknown", "blocked", "cancelled", "failed"}
                                                else "UNEXPECTED_STATE"))
            if self.clock() >= deadline:
                raise AcceptanceError("RUN_WAIT_EXPIRED_NO_REPLAY")
            self.sleep(0.5)
        receipt = settled_receipt(run, amount, self.currency)
        items = self.api.request("GET", self.base + "/turns?limit=100")["items"]
        result = next((item for item in items if item["id"] == tid), None)
        if not result or result.get("state") != "completed" or not result.get("response_available"):
            raise AcceptanceError("DURABLE_RESPONSE_MISSING")
        self.journal.append({"event": "settled", "turn_id": tid, **receipt,
                             "response_sha256": hashlib.sha256(result["response_text"].encode()).hexdigest()})
        return result, receipt

    def execute(self) -> dict:
        ready = preflight(self.api, self.workspace_id, self.conversation_id)
        self.journal.append({"event": "preflight", **ready})
        if ready["status"] != "READY":
            return {"status": "BLOCKED", "reasons": ready["reasons"], "provider_requests_started": 0}
        if ready["reservation_currency"] != self.currency:
            raise AcceptanceError("ACCEPTANCE_CURRENCY_MISMATCH")
        count = 3 if self.no_answer else 2
        if type(self.max_total) is not int or self.max_total < count * ready[self.reservation_field]:
            raise AcceptanceError("ACCEPTANCE_COST_CEILING")
        marker = "ACCEPT-" + uuid4().hex
        content = f"Acceptance reference. The verification code is {marker}."
        source = self.write("POST", self.workspace + "/knowledge/sources", {
            "request_id": str(uuid4()), "title": "Synthetic Local acceptance reference", "content": content,
            "format": "text", "visibility": "private"})
        sid = identifier(source["id"])
        self.journal.append({"event": "synthetic_source", "source_id": sid})
        hits = self.api.request("GET", self.workspace + "/knowledge/search?" + urlencode({"q": marker}))["items"]
        hit = next((item for item in hits if item["source_id"] == sid), None)
        if hit is None or hit["quote"] != content[hit["start"]:hit["end"]]:
            raise AcceptanceError("RETRIEVAL_EVIDENCE_MISSING")
        claim = {key: hit[key] for key in ("source_id", "revision", "content_sha256", "start", "end", "quote")}
        verification = self.api.request("POST", self.workspace + "/knowledge/citations/verify", claim)
        if verification.get("verified") is not True:
            raise AcceptanceError("CITATION_NOT_VERIFIED")
        selection = {"knowledge": [claim], "memory": []}
        first, first_receipt = self.turn(
            "What is the verification code in the selected reference? Answer with only the exact code.",
            ready, selection)
        evidence = first.get("response_evidence", [])
        if (first.get("grounding_state") != "cited" or first["response_text"].strip() != marker
                or len(evidence) != 1 or evidence[0].get("kind") != "knowledge_quote"
                or any(evidence[0].get(key) != claim[key] for key in
                       ("source_id", "revision", "content_sha256", "start", "end"))):
            raise AcceptanceError("GROUNDED_RESPONSE_INVALID")
        second, second_receipt = self.turn(
            "Repeat only the exact verification code from your previous answer. Do not invent a new code.", ready)
        if second["response_text"].strip() != marker:
            raise AcceptanceError("SECOND_TURN_CONTEXT_INVALID")
        receipts = [first_receipt, second_receipt]
        no_answer = "NOT_RUN"
        if self.no_answer:
            third, third_receipt = self.turn(
                "According only to the selected reference, what is the unknown planet's population? "
                "If it is not specified, return no_answer.", ready, selection)
            receipts.append(third_receipt)
            if third.get("grounding_state") != "no_answer" or third.get("response_evidence"):
                raise AcceptanceError("NO_ANSWER_INVALID")
            no_answer = "PASS"
        return {"status": "PASS", "two_turn": "PASS", "grounded_reference": "PASS", "no_answer": no_answer,
                "provider_requests_started": count, "receipts": receipts,
                f"actual_total_{self.unit}": sum(row[f"actual_{self.unit}"] for row in receipts),
                "revocation_during_run": "NOT_RUN", "independent_retrieval_benchmark": "NOT_RUN",
                "browser_acceptance": "NOT_RUN", "phase_acceptance": "NOT_CLAIMED"}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-url", default="http://127.0.0.1:8000")
    parser.add_argument("--workspace-id", required=True)
    parser.add_argument("--conversation-id", required=True, help="An existing empty private test conversation")
    parser.add_argument("--execute", action="store_true", help="Authorize adding synthetic data and at most 2/3 paid calls")
    parser.add_argument("--no-answer", action="store_true", help="Add a third, explicitly budgeted no-answer call")
    ceiling = parser.add_mutually_exclusive_group()
    ceiling.add_argument("--max-total-microusd", type=int)
    ceiling.add_argument("--max-total-microcredits", type=int)
    parser.add_argument("--wait-seconds", type=int, default=90, choices=range(5, 181))
    parser.add_argument("--output-dir", type=Path, default=ROOT / ".local/acceptance")
    args = parser.parse_args(argv)
    journal = None
    try:
        if args.execute and ((args.max_total_microusd or args.max_total_microcredits or 0) <= 0):
            raise AcceptanceError("EXPLICIT_COST_CEILING_REQUIRED")
        api = LocalApi(args.api_url)
        wid, cid = identifier(args.workspace_id), identifier(args.conversation_id)
        if subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT):
            raise AcceptanceError("CLEAN_SOURCE_REQUIRED")
        sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        journal = Journal(args.output_dir / ("model-knowledge-" + uuid4().hex + ".jsonl"), {
            "schema": "model-knowledge-acceptance-v1", "source_sha": sha,
            "started_at": datetime.now(timezone.utc).isoformat(), "workspace_id": wid, "conversation_id": cid,
            "mode": "execute" if args.execute else "read_only_preflight",
            "max_total_microusd": args.max_total_microusd,
            "max_total_microcredits": args.max_total_microcredits,
            "execution_kind": "local_api_preflight" if not args.execute else "local_api_provider_scenario",
            "runtime_images": runtime_images()})
        if args.execute:
            result = Acceptance(api, wid, cid, journal, max_total_microusd=args.max_total_microusd,
                                max_total_microcredits=args.max_total_microcredits,
                                no_answer=args.no_answer, wait_seconds=args.wait_seconds).execute()
        else:
            result = preflight(api, wid, cid)
        journal.append({"event": "finished", **result})
        print(json.dumps(result, sort_keys=True))
        return 0 if result["status"] in {"PASS", "READY"} else 1
    except (AcceptanceError, OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        code = str(error) if isinstance(error, AcceptanceError) and re.fullmatch(r"[A-Z0-9_]+", str(error)) else "ACCEPTANCE_ABORTED"
        result = {"status": "STOPPED", "code": code, "automatic_replay": False,
                  "phase_acceptance": "NOT_CLAIMED"}
        if journal:
            try:
                journal.append({"event": "finished", **result})
            except OSError:
                result["journal_write_failed"] = True
        print(json.dumps(result, sort_keys=True))
        return 2
    finally:
        if journal:
            journal.close()


def runtime_images() -> list[dict]:
    """Observe only image identity/revision, never Docker environment or secrets."""
    rows = []
    template = '{{json .Image}} {{json (index .Config.Labels "org.opencontainers.image.revision")}}'
    for service in ("api", "chat-model-worker"):
        try:
            raw = subprocess.check_output(["docker", "inspect", "--format", template,
                                           f"agentic-company-local-{service}-1"],
                                          text=True, stderr=subprocess.DEVNULL, timeout=5).strip()
            image, revision = raw.split(" ", 1)
            image, revision = json.loads(image), json.loads(revision)
            rows.append({"service": service, "image": image if re.fullmatch(r"sha256:[0-9a-f]{64}", image) else None,
                         "revision": revision if isinstance(revision, str) and re.fullmatch(r"[0-9a-f]{40}", revision) else None})
        except (OSError, ValueError, TypeError, subprocess.SubprocessError):
            rows.append({"service": service, "image": None, "revision": None})
    return rows


if __name__ == "__main__":
    raise SystemExit(main())
