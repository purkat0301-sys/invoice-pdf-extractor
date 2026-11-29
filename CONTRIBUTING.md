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

## Dependency pins

CI installs third-party packages with `constraints-ci.txt` and uses GitHub Actions pinned to commit SHAs. To refresh the pins, run `uv pip compile pyproject.toml --extra dev --universal --python-version 3.10 -o constraints-ci.txt`, run the tests, and open a pull request.
