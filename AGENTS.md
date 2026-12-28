# Development guide

Run commands from the checkout root with Python 3.12. Runtime and tests use the standard library.

- `python -B -m unittest discover -s tests -v` runs the complete offline suite.
- `python -B -m vtuber_studio demo` exercises the synthetic workflow.
- `python -B -m vtuber_studio inspect <collection.json> --scene <scene> --source <source>` reads an explicitly supplied scene export. The tests generate their own data.

Keep fixtures synthetic. Never commit exported collections, credentials, recordings, avatar files or machine-specific settings. Preserve read-only scene inspection. New adapters must be opt-in and testable without devices or network access.

Keep expression controls separate from wardrobe controls. Approval covers an immutable preview. Add a regression test for each change to confirmation, stale state or recovery. Keep the examples in README and docs in sync with the public API.
