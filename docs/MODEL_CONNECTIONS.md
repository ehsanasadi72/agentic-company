# Connect your first model

The Local sample works without a model. Set up an optional model connection when you want replies from the Workspace Assistant or a specialist. Use a key and HTTPS endpoint controlled by your organization.

## Prepare credential storage

The API encrypts saved provider keys. Before adding the first connection, provision a dedicated Fernet key file for the installation. On a Linux host with the default Docker UID mapping, use the checkout's private `.local` directory.

```sh
make local-init
python3 - <<'PY'
import base64
import os
import secrets
from pathlib import Path

path = Path(".local/provider-master.key")
try:
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
except FileExistsError:
    raise SystemExit("A key file already exists. Keep it and use its current path.")
with os.fdopen(descriptor, "wb") as key:
    key.write(base64.urlsafe_b64encode(secrets.token_bytes(32)) + b"\n")
PY
sudo chown 10001:10001 .local/provider-master.key
```

Set `AGENTIC_COMPANY_PROVIDER_MASTER_KEY_PATH` in `.local/local.env` to the file's absolute path. Use a regular file with owner-only permissions, readable by UID 10001 in the API and Chat Model Worker containers. For Docker with user namespaces, use the host UID that maps to container UID 10001. Run `make local-up` again to apply the mount. On an OIDC installation use the selected private server env file. Retain the key securely for recovery.

## Configure an Agent

1. As Workspace admin, open **Settings → Model connections → Add connection**. Select the provider type. Enter the public HTTPS base URL and provider key in separate fields, then select **Save connection**. The URL uses port 443 and contains no credentials, query or fragment. Loopback and private network endpoints are rejected. Saving records the configuration.
2. Open **Models for this connection → Add model**. Register the model ID documented by the provider. **Find provider models** can query the configured endpoint, and the list shows provider-reported information.
3. Open **Confirm model limits** and enter the documented context and output limits. Under **Configure token pricing**, enter the expected input and output rates per million tokens for the same model. Confirm the declared source of the limits.
4. Expand **Budget and unresolved model requests** and save a Workspace limit in the same currency as the rates. The app reserves the maximum for an admitted Run.
5. In the model profile, open **Assign to an Agent** and select **Assign model**. For a Workspace Assistant reply, use the Agent selected under **Assistant → Workspace context → Setup**.

For a model with verified image support or an alternate response ID, see **Edit model → Model compatibility**. Image input requires consent for the current attachment manifest. Reconfirming a changed connection clears compatibility and requires current pricing and limits.

## Request and inspect one reply

1. In **Assistant**, send a small synthetic prompt such as “Give me two questions to ask before a fictional workshop.” For a reply-only check, choose **Reply only** if the after-reply control appears.
2. Review the provider, the information to be sent, and the maximum reservation. Check any suggested Knowledge excerpts before including them. Select **Confirm model request** when ready.
3. Open **Run details** in the reply. Treat the business Task and the model Run as separate records.

- **Completed.** The app received a response and recorded usage. Its cost is calculated from your declared rate for the pinned revision.
- **Queued or dispatching.** The reservation is held while the worker prepares or sends the request. Review worker health if the state remains unchanged.
- **Unknown.** The provider outcome could not be confirmed. Check the provider-side record before requesting another response. An administrator can reconcile usage from evidence under **Settings → Model connections → Budget and unresolved model requests → Unknown model requests**.

If setup is incomplete, open the readiness details for the request and follow the missing model, limits, rate, or budget status. See [Operations and recovery](OPERATIONS.md) for worker diagnostics.
