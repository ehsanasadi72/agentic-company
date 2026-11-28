#!/usr/bin/env python3
"""Git invokes this only inside an isolated worker. Never log a token."""
import os
import sys

prompt = " ".join(sys.argv[1:]).lower()
if "username" in prompt:
    print(os.environ.get("AGENTIC_COMPANY_GIT_AUTH_USERNAME", ""))
elif "password" in prompt:
    path = os.environ.get("AGENTIC_COMPANY_GIT_TOKEN_FILE", "")
    if not path:
        sys.exit(1)
    with open(path, encoding="utf-8") as file:
        sys.stdout.write(file.read().strip() + "\n")
else:
    sys.exit(1)
