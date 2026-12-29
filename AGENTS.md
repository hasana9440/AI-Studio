# Rahasya AI Studio development rules

- Work incrementally in the existing FastAPI, SQLite, React and Vite project. Read PROJECT_CONTEXT.md, ROADMAP.md and CHANGELOG.md first. Check Git status and preserve user changes. Stop after the requested phase.
- Budget is ₹0. Never purchase credits, activate billing or make chargeable requests. Require explicit user approval before changing the budget. Prefer local open source tools. Investigate a free fallback and verify terms before adding any external service. Never bypass quotas. Keep export usable with every provider offline.
- Target Windows PowerShell, i3-7020U, 12 GB RAM and 2 GB Radeon 520. No CUDA. Limit concurrency. Avoid large installs and model downloads. Explain hardware limits honestly.
- Keep keys in ignored backend/.env only. Never print keys, bundle credentials or send private material without explicit configuration. Validate media and paths. Use subprocess argument lists, timeouts and private temporary work areas.
- Preserve original media, project records and database. Use additive migrations and isolated test fixtures. Avoid filename reuse and stale outputs. Use a single Uvicorn worker.
- Run python -B backend/tests/test_api.py and python -B backend/tests/test_render.py from the root. Disable or mock external providers. For local media verification use the optional --saved test only with authorized project data. Never run tests against the production DB. In frontend run npm.cmd run lint and npm.cmd run build.
- Keep Telugu Unicode and the dark purple interface. Update documentation and report results, limitations, files changed, restart commands and manual checks after each phase.
