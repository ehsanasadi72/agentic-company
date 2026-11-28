.DEFAULT_GOAL := help
PYTHON ?= python3
VENV ?= .venv
TEST_PYTHON := $(abspath $(VENV))/bin/python
export ENV_FILE BACKUP CONFIRM SERVICE SECRET REPORT

.PHONY: help setup test test-api test-scripts test-web check unit up down status logs doctor local-report \
 local-init local-config local-doctor local-up local-down local-stop local-restart local-status local-logs local-smoke \
 server-init server-config server-doctor server-build server-install server-permissions server-up server-down \
 server-model-check server-report server-watch server-identity-check server-stop server-restart server-recreate server-set-secret server-status server-logs server-health server-smoke server-migrate server-backup \
 server-validate-backup server-restore server-upgrade

help:
	@echo 'Local:  make local-init local-up local-smoke local-status local-logs local-down'
	@echo 'Local runtime identity: make local-report'
	@echo 'Server: make server-init; configure private files; make server-build server-permissions server-doctor server-up server-smoke'
	@echo 'First install after configuration: make server-install (build, permissions, preflight, migrate, start, smoke)'
	@echo 'Identity: make server-identity-check REPORT=.local/acceptance/identity-001.json'
	@echo 'Runtime evidence: make server-report REPORT=.local/acceptance/runtime-001.json'
	@echo 'Paid model probe: make server-model-check SERVICE=planner-worker CONFIRM=SEND_MODEL_PROBE'
	@echo 'Ops:    make server-backup; make server-restore BACKUP=... CONFIRM=RESTORE_EMPTY'
	@echo 'Upgrade: make server-upgrade CONFIRM=UPGRADE_PRIVATE_SERVER'
	@echo 'Dev:    make setup test check'
	@echo 'Options: ENV_FILE=.local/server.env SERVICE=api BACKUP=/private/new-backup-directory'
	@echo 'Read docs/DEPLOYMENT.md and docs/OPERATIONS.md before server operations.'

setup:
	$(PYTHON) -c 'import sys; assert sys.version_info >= (3, 12), "Python 3.12+ is required"'
	$(PYTHON) -m venv $(VENV)
	$(TEST_PYTHON) -m pip install -e './apps/api[dev]'
	npm --prefix apps/web ci

test-api:
	cd apps/api && $(TEST_PYTHON) -m pytest -q
test-scripts:
	PYTHONPATH=apps/api $(TEST_PYTHON) -m pytest scripts/tests -q
test-web:
	npm --prefix apps/web test
	npm --prefix apps/web run build
test: test-api test-scripts test-web
unit: test
check:
	git diff --check
	$(PYTHON) -m compileall -q apps/api/agentic_company scripts
	@for script in scripts/*.sh; do bash -n "$$script"; done

up: local-up
down: local-down
status: local-status
logs: local-logs
doctor: local-doctor

local-report:
	$(PYTHON) scripts/local_runtime_report.py

local-init local-config local-doctor local-up local-down local-stop local-restart local-status local-logs local-smoke:
	$(PYTHON) scripts/deploy.py local $(patsubst local-%,%,$@)

server-init server-config server-doctor server-build server-install server-permissions server-up server-down server-stop server-restart \
server-model-check server-report server-watch server-identity-check server-recreate server-set-secret server-status server-logs server-health server-smoke server-migrate server-backup server-validate-backup server-restore server-upgrade:
	$(PYTHON) scripts/deploy.py server $(patsubst server-%,%,$@)
