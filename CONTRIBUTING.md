# Contributing

This project is early and small. Useful contributions:

- A failing test plus a **redacted** digital PDF (no real names, account numbers, or tax IDs)
- Parser fixes with tests
- Documentation that stays factual (no invented star counts, reviews, or revenue claims)

How to work:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

Regenerate the bundled example PDFs with `python scripts/make_examples.py`.
