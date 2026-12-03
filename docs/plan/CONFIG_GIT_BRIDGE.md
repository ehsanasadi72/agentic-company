# Optional offline configuration Git bridge

Source [PR #67](https://github.com/ehsanasadi72/agentic-company/pull/67). This is an operator-controlled transport for the existing reference-only portable manifest, not an external runtime or automatic sync agent.

## Export (native to Git)

1. Read the selected native commit's GET /api/workspaces/{wid}/version-control/commits/{commit_id}/portable response. Save its manifest member as JSON; preserve the server's manifest_sha256 as the reviewed digest.
2. Use a trusted local bare Git repository reserved for configuration transfer. With the API package installed or on PYTHONPATH, run scripts/config_git_bridge.py --git-dir /path/to/bridge.git export --manifest manifest.json --expected-manifest-sha256 REVIEWED_DIGEST --expected-head empty (or the exact full previous commit SHA). The script creates one ordinary non-executable root file, agentic-company-config.json, on refs/heads/agentic-config; it compares the reviewed head, verifies the created Git object chain and atomically updates the ref. It refuses to overwrite a diverged ref or discard other files. It emits a bounded proof JSON. No automatic fetch or push.
3. An operator may separately transfer that ref using their approved Git hosting workflow. Such transfer does not activate anything in Agentic Company.

## Import (Git to native)

1. In a trusted local bare repository containing the selected Git commit, run scripts/config_git_bridge.py --git-dir /path/to/bridge.git import-proof --commit FULL_COMMIT_SHA to obtain proof JSON. No network, worktree checkout, hooks, submodule or archive extraction.
2. POST the proof object to /api/workspaces/{wid}/version-control/branches/{name}/git-import-preview. The API verifies SHA-1/SHA-256 object identities, exact commit tree, single regular manifest blob, canonical bytes, current scoped references and dependency locks. Inspect the diff, exact proof_sha256, generation and head_commit_id.
3. POST to the same branch's /git-import endpoint with request_id, proof, expected_proof_sha256, expected_generation, expected_head, and a short message. An authorized editor can create a native commit only on an unprotected branch. Native source commit message records the verified Git commit/blob identity and proof digest. Same request replay is idempotent. A changed head or proof requires another preview.
4. Use the existing native independent review and merge flow to move protected main. Runtime activation remains a separate future contract.

Object hashes prove object consistency, not a remote origin, trusted Git signer or permission. No portable private bytes, arbitrary files, secrets, provider credentials or cross-workspace content remapping are supported. Git credentials, fetch/push and local repository administration remain with the operator; no Git service is required. Do not claim acceptance before the actual Codex checks.
