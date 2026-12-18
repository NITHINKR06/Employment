# GitHub Copilot Instructions

All rules in `AGENTS.md` at the repository root apply to every change in this repository.

Before committing, pushing, or updating any Pull Request:
- Run `cd backend && uv sync --extra dev && uv run pytest -q && uv run alembic heads` and `configure_mappers()` check.
- Run `cd frontend && pnpm run lint && pnpm run build` when `frontend/` is modified.
- Validate all `docker-compose*.yml` files (`docker compose -f <file> config --quiet`) and `bash -n` on shell scripts.
- Ensure explicit error handling and clear comments (what, how, where it connects) on all new/edited code.
- Never push directly to `main`; always use an issue, branch, and PR.
