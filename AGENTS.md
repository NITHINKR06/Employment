# Mandatory AI Agent Rules — ProMarket

Every AI coding agent (Antigravity, Gemini, Claude, Codex, Copilot, or any other automated contributor) working in this repository **must** follow these rules by default before committing, pushing, or opening a Pull Request.

## 1. Mandatory Pre-Commit & Pre-PR Verification Gate

Do **not** rely solely on GitHub Actions CI to catch errors. Before running `git commit`, `git push`, or `gh pr create`, you **must** run and verify all relevant checks locally in a controlled environment:

1. **Backend Tests, Mappers & Migrations** (whenever `backend/` is touched):
   ```bash
   cd backend
   uv sync --extra dev
   uv run pytest -q
   uv run alembic heads   # must show a single linear head
   uv run python -c "import app.seed; from sqlalchemy.orm import configure_mappers; configure_mappers()"
   ```
2. **Frontend Lint, Typecheck & Production Build** (whenever `frontend/` is touched or before final release PRs):
   ```bash
   cd frontend
   pnpm run lint
   pnpm run build
   ```
   - Never ignore ESLint, TypeScript, or Next.js build warnings/errors (including `⨯ ESLint:` serialization or parser errors). If an error or warning occurs, fix it or explicitly report it before proceeding.
3. **Docker & Compose Validation** (whenever `docker/`, `docker-compose*.yml`, or `Dockerfile*` is touched):
   ```bash
   docker compose -f docker-compose.yml config --quiet
   docker compose -f docker-compose.ha.yml config --quiet
   docker compose -f docker-compose.pg-ha.yml config --quiet
   docker compose -f docker-compose.observability.yml config --quiet
   ```
   - If a `Dockerfile` is modified, run `docker build` to verify it builds cleanly.
4. **Shell Scripts & Terraform** (whenever `scripts/` or `infra/terraform/` is touched):
   ```bash
   bash -n scripts/*.sh
   docker run --rm -v "$(pwd)/infra/terraform:/workspace" -w /workspace hashicorp/terraform:1.9 fmt -check -recursive
   docker run --rm -v "$(pwd)/infra/terraform:/workspace" -w /workspace hashicorp/terraform:1.9 validate
   ```

## 2. Error Handling & Code Quality

- **Explicit error handling:** Never swallow exceptions silently or leave network/DB calls without timeouts, bounded retries (reads only — never blindly retry non-idempotent booking/payment writes), and meaningful HTTP error responses (`401`, `403`, `409`, `503`).
- **Clear comments:** Every new or edited module, function, and non-trivial block must include concise comments explaining **what** it does, **how** it works, and **where** it connects.

## 3. Git & PR Workflow

- **No direct pushes to `main`.** Every change must flow through:
  `GitHub Issue -> Feature/Fix Branch -> Local Verification -> Pull Request -> Review -> Merge`.
- Reference the corresponding issue (`Closes #<id>`) in the PR description.
- Use clean Conventional Commit titles (`feat(scope): ...`, `fix(scope): ...`, `docs: ...`, `ci: ...`, `infra: ...`).
