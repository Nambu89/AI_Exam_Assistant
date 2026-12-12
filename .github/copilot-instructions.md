# Copilot repository instructions

- Use Python 3.10–3.12, as specified in `backend/pyproject.toml`.
- For deterministic offline checks, set `MODEL_PROVIDER=local` and
  `KNOWLEDGE_BACKEND=graphrag`. Do not make live Azure or Gemini API calls in tests.
- Keep Microsoft Agent Framework dependencies within their current pinned minor
  ranges in `backend/pyproject.toml` (for example, `agent-framework-core>=1.11.0,<1.12`).
  Do not add dependencies unless requested.
- From the repository root, validate with `ruff check backend`, `pytest backend -q`,
  and `python backend/evals/run_eval.py --gold data/eval/gold_qa.jsonl --out /tmp/eval-report.json`.
- In `frontend/`, run `npm run lint`, `npm test`, and `npm run build`.
- Keep diffs minimal and scoped to the issue.
