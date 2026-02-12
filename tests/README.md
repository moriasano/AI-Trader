# Tests

Unit tests for data layer, database, and model. Run from the **project root**:

```bash
pytest tests/ -v
```

Tests use a **temporary DB** and (for model tests) a **temporary model cache**; they do not touch your real `ai_trader_local.db`. See `conftest.py` for fixtures. The fetch test may skip if the network or Yahoo Finance is unavailable.
