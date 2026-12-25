# 0004. Declarative VPS Provisioning, TLS Edge, and Automated CD

## Status

Accepted

## Context

Running a production ETL service on a single VPS requires automated HTTPS termination, reproducible host hardening, minimal Docker build contexts, and zero-touch deployments from `main`.

Main challenges:

* Eliminating manual SSH configuration drift when provisioning or migrating a production VPS.
* Providing automated TLS certificates without maintaining a separate paid domain during early production stages.
* Preventing unverified or vulnerable code from reaching the production server.

## Decision

* **TLS Reverse Proxy:** Added `Caddy` (`caddy:2-alpine`) as the public edge proxy on ports `80`/`443` with automatic Let's Encrypt TLS via `sslip.io`, binding FastAPI (`8000`) and PostgreSQL (`5432`) strictly to `127.0.0.1`.
* **Declarative Host Provisioning:** Introduced `deploy/ansible/` (`playbook.yml`, `ansible.cfg`, `requirements.yml`, `inventory.ini.example`) using `deb822_repository` and `community.docker.docker_compose_v2` to idempotently configure Docker, `ufw`, `fail2ban`, a non-root deploy user, and `.env` permissions, validated via `ansible-lint` (`production` profile).
* **Gated CI/CD & Lean Build Context:** Tightened `.dockerignore` and configured `.github/workflows/ci-cd.yml` so production deployment (`git pull` + `docker compose up -d --build` + `/health` verification) runs only after `pre-commit`, `pip-audit`, `gitleaks`, `pytest`, and `docker build` pass.

## Consequences

### Pros

* Any clean Ubuntu 24.04 VPS can be bootstrapped from scratch in minutes with verifiable idempotency (`--check --diff`).
* Automatic HTTPS and gated deployments minimize manual operational toil.

### Cons

* Single-node deployment still incurs brief container recreation downtime during `docker compose up -d --build`.
