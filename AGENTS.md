# Repository Guidelines

## Project Structure

Read `HANDOVER.md` before changing the project. Follow its staged plan and keep changes within the approved stage. Record architectural decisions in `docs/architecture.md` and update `README.md` when setup or usage changes.

- `backend/app/main.py` creates the FastAPI app and registers routes under `/api/v1`.
- `backend/app/api/routes/` contains HTTP handlers, including the health check.
- `backend/app/collectors/openf1.py` handles OpenF1 requests and response validation. Keep external calls separate from routes and persistence.
- `backend/tests/` contains the offline test suite.

## Local Development

Use Python 3.12. From the repository root, create and activate a virtual environment, then install development and runtime dependencies.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements-dev.txt
cd backend
```

Run these commands from `backend/` with the environment active.

- `python -m uvicorn app.main:app --reload` starts the development server.
- `python -m pytest -v` runs the full suite.
- `python -m pytest tests/test_openf1.py -q` runs collector tests only.

With the server running, verify that `curl http://127.0.0.1:8000/api/v1/health` returns `{"status":"ok"}`.

## Coding Style

Use four spaces, type hints, `snake_case` for functions and modules, `PascalCase` for classes, and `UPPER_CASE` for constants. Use English identifiers and Brazilian Portuguese for project documentation. No formatter or linter is configured.

## Testing Guidelines

Name files `test_*.py` and functions `test_*`. Mark asynchronous tests with `pytest.mark.anyio`. Use HTTPX `ASGITransport` for FastAPI routes and `MockTransport` for OpenF1 responses. Cover successful requests, empty seasons, malformed data, and network failures. Keep live API checks separate from automated tests.

## Commits and Pull Requests

Work on `dev`. Follow the English Conventional Commits style used in recent history, such as `feat: add OpenF1 client for season meetings and sessions`.

For review, summarize changes, affected files, test results, and outstanding decisions. Link related issues when applicable. At each stage, propose a commit message and wait for approval before committing or starting the next stage.
