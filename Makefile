.PHONY: db-reset db-migrate upgrade typecheck clean ansible-lint

SHELL := /bin/bash

MSG ?= auto_migration

db-reset:
	@echo "=== Dropping and recreating database architecture ==="
	docker compose exec -T db dropdb -U postgres --if-exists --force job_radar
	docker compose exec -T db createdb -U postgres job_radar
	uv run alembic upgrade head
	@echo "=== Database successfully sterilized and migrated ==="

db-migrate:
	@echo "=== Generating automated database revision script ==="
	uv run alembic revision --autogenerate -m "$(MSG)"
	@echo "=== Revision script successfully compiled inside versions/ ==="

upgrade: ## Upgrade lockfile dependencies and sync virtual environment
	uv lock --upgrade
	uv sync
	uv run pre-commit run --all-files

typecheck: ## Run static typing check via mypy daemon
	uv run dmypy run -- --config-file pyproject.toml .

clean: ## Clear python, pytest, ruff, mypy cache
	-find . -type d -name "__pycache__" -not -path "./.venv/*" -prune -exec rm -rf {} +
	uv run dmypy stop || true
	rm -rf .pytest_cache .ruff_cache .mypy_cache .dmypy.json

ansible-lint: ## Lint Ansible playbooks and install required collections
	@set -e -o pipefail; \
	if [ ! -d "$$HOME/.ansible/collections/ansible_collections/community/general" ] || [ ! -d "$$HOME/.ansible/collections/ansible_collections/community/docker" ]; then \
		for i in 1 2 3; do \
			ANSIBLE_CONFIG=deploy/ansible/ansible.cfg uvx --from ansible-core ansible-galaxy collection install -r deploy/ansible/requirements.yml --no-deps 2>&1 | grep -vE "CryptographyDeprecationWarning|hazmat\.primitives\.asymmetric\.dsa" && break || { [ $$i -eq 3 ] && exit 1 || sleep 5; }; \
		done; \
	fi; \
	ANSIBLE_CONFIG=deploy/ansible/ansible.cfg uvx ansible-lint deploy/ansible/playbook.yml 2>&1 | grep -vE "CryptographyDeprecationWarning|hazmat\.primitives\.asymmetric\.dsa"
