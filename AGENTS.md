# AGENTS.md

Instructions for AI coding agents working in this repository.

- Install: `pip install -e ".[dev]"`. Test: `pytest`. Run: `rpau k|check` (prints JSON).

## Rules

1. Cite the source of every formula in its docstring.
2. Test every new calculation against a publicly available published value, or a hand calculation shown in a comment.
3. Units are metric: metres, km/h, seconds, percent grade.
4. Reject bad input with `ValueError`. Never silently adjust engineering inputs.
5. Keep stdout valid JSON.
6. Never add project, client or employer data. Use synthetic data only.
7. Do not copy tables from paid Austroads guides. Compute values, and test against public road authority documents.
8. Do not assume state-specific values. Expose them as options.
