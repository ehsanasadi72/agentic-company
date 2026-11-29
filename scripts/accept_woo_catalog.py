#!/usr/bin/env python3
"""Check one project-linked WooCommerce Staging without changing its catalog."""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from accept_model_knowledge import AcceptanceError, Journal, LocalApi, ROOT, identifier


def staging_target(api, workspace_id, project_id, site_id, environment_id):
    workspace, project, site, environment = map(identifier, (workspace_id, project_id, site_id, environment_id))
    root = f"/api/workspaces/{workspace}"
    project_row = api.request("GET", f"{root}/projects/{project}")
    if project_row["status"] != "active":
        raise AcceptanceError("ACTIVE_PROJECT_REQUIRED")
    page = api.request("GET", f"{root}/projects/{project}/sites?limit=100")
    matches = [(item, env) for item in page["items"] if item["id"] == site
               for env in item["environments"] if env["id"] == environment]
    if len(matches) != 1:
        raise AcceptanceError("PROJECT_SITE_TARGET_UNAVAILABLE")
    site_row, env = matches[0]
    if env["kind"] != "staging" or env["status"] != "active" or site_row["status"] != "active":
        raise AcceptanceError("ACTIVE_STAGING_REQUIRED")
    route = f"{root}/projects/{project}/sites/{site}/environments/{environment}/catalog"
    state = api.request("GET", route)["status"]
    return route, {**env, "workspace_id": workspace, "project_id": project,
                   "project_version": project_row["version"]}, state == "configured"


def read_case(api, route, env, sku, expected_type):
    report = api.request("POST", route, {"sku": sku, "expected_environment_version": env["version"],
                                       "expected_project_version": env["project_version"]})
    expected_status = "not_found" if expected_type is None else "found"
    if (report.get("workspace_id") != env["workspace_id"] or report.get("site_id") != env["site_id"] or
            report.get("project_id") != env["project_id"] or report.get("project_version") != env["project_version"] or
            report.get("environment_version") != env["version"] or
            report.get("environment_id") != env["id"] or report.get("origin") != env["origin"] or
            report.get("sku") != sku or report.get("status") != expected_status):
        raise AcceptanceError("CATALOG_EVIDENCE_SCOPE_OR_STATUS_INVALID")
    product, variations = report.get("product"), report.get("variations")
    if expected_type is None:
        matches = product is None and variations == [] and report.get("variation_count") == 0
    else:
        matches = isinstance(product, dict) and product.get("type") == expected_type and product.get("sku") == sku
        if expected_type == "variable":
            count = report.get("variation_count")
            matches = (matches and type(count) is int and count > 0 and isinstance(variations, list)
                       and len(variations) == min(100, count))
        else:
            matches = matches and variations == [] and report.get("variation_count") == 0
    if not matches:
        raise AcceptanceError("CATALOG_PRODUCT_TYPE_OR_VARIATIONS_INVALID")
    fields = {key: value for key, value in report.items() if key != "sha256"}
    encoded = json.dumps(fields, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("ascii")
    digest = hashlib.sha256(encoded).hexdigest()
    if digest != report.get("sha256"):
        raise AcceptanceError("CATALOG_EVIDENCE_HASH_INVALID")
    return {"case": expected_type or "missing", "variation_count":report["variation_count"], "evidence_sha256":digest}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("workspace", "project", "site", "environment"):
        parser.add_argument(f"--{key}-id", required=True)
    parser.add_argument("--api-url", default="http://127.0.0.1:8000")
    parser.add_argument("--execute", action="store_true", help="Read two specified products and one missing SKU")
    parser.add_argument("--simple-sku")
    parser.add_argument("--variable-sku")
    parser.add_argument("--output-dir", type=Path, default=ROOT / ".local/acceptance")
    args = parser.parse_args(argv)
    journal = None
    result = {"status": "STOPPED"}
    try:
        skus = [value.strip() for value in (args.simple_sku or "", args.variable_sku or "")]
        if args.execute and (not all(skus) or skus[0] == skus[1]):
            raise AcceptanceError("DISTINCT_APPROVED_SKUS_REQUIRED")
        api = LocalApi(args.api_url, timeout=25)
        route, env, configured = staging_target(api, args.workspace_id, args.project_id,
                                                args.site_id, args.environment_id)
        if not configured:
            result = {"status": "BLOCKED", "reason": "STAGING_CATALOG_CREDENTIAL_UNAVAILABLE"}
        elif not args.execute:
            result = {"status": "READY", "environment_version": env["version"]}
        else:
            journal = Journal(args.output_dir / f"woo-catalog-{uuid4().hex}.jsonl", {
                "schema": "woo-catalog-acceptance-v2", "environment_id": env["id"],
                "environment_version": env["version"], "project_id": env["project_id"],
                "project_version": env["project_version"], "utc": datetime.now(timezone.utc).isoformat()})
            cases = []
            for sku, kind in zip([*skus, "agentic-company-missing-" + uuid4().hex], ("simple", "variable", None), strict=True):
                journal.append({"event": "lookup_started", "case": kind or "missing"})
                evidence = read_case(api, route, env, sku, kind)
                journal.append({"event": "lookup_verified", **evidence})
                cases.append(evidence)
            result = {"status": "PASS", "cases": cases, "environment_version": env["version"]}
    except (AcceptanceError, OSError, TypeError, ValueError, KeyError) as exc:
        code = str(exc) if isinstance(exc, AcceptanceError) else "CATALOG_ACCEPTANCE_ABORTED"
        result = {"status": "STOPPED", "reason": code}
    finally:
        if journal:
            try:
                journal.append({"event": "finished", **result})
            except OSError:
                result = {"status": "STOPPED", "reason": "CATALOG_JOURNAL_WRITE_FAILED"}
            finally:
                journal.close()
    print(json.dumps(result, sort_keys=True))
    return {"READY": 0, "PASS": 0, "BLOCKED": 1, "STOPPED": 2}[result["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
