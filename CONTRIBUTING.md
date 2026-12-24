# CONTRIBUTING.md — Contributing to Shopee Affiliate AI Studio

## Development Environment
- Windows 11 + PowerShell 5.1 (or cross-platform Python `>=3.10`)
- Python `3.14.10` with `pydantic >= 2.0`
- Node.js `>= 22.19` (currently `v26.14.0`) for Phase 5 HyperFrames/OpenMotion
- FFmpeg `>= 6.1` (currently `9.1`) on `PATH`

## Conventions
1. **Typed schemas first:** Add or modify Pydantic v2 models in `src/shopee_studio/models/` before changing agent or workflow logic.
2. **Single stage ownership:** Every `WorkflowStage` must have exactly one owning agent in `src/shopee_studio/agents/registry.py`.
3. **Explicit routing:** Never hardcode deprecated model names. Register models and fallback chains in `config/models.json`.
4. **License separation:** Never copy AGPL-3.0 code into `src/shopee_studio/`. Wrap AGPL-3.0 tools out-of-process.
5. **Truthful health checks:** Providers must report actual runtime availability (`Installed and verified` only after a real probe succeeds).
6. **Secrets:** Never commit `.env` or real tokens. Use `.env.example` for new variable names.

## Verification Checklist (Run Before Every Commit)

```powershell
# Run unit tests
$env:PYTHONPATH = "src"; python -m unittest discover -s tests -v

# Regenerate knowledge graph and verify 0 duplicate stage owners
$env:PYTHONPATH = "src"; python -m shopee_studio graph

# Verify read-only audit runs cleanly
$env:PYTHONPATH = "src"; python -m shopee_studio audit

# Confirm no secrets or media artifacts are staged
git status
```
