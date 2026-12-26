# Project development rules
- Preserve the real LangGraph supervisor, custom state, SQLite checkpoints, and actual interrupt/Command resume pattern.
- Keep policy calculations deterministic and versioned; never allow LLM suggestions to bypass eligibility, clarification or human approval.
- Never execute real payments/mail or add credentials to Git. Demo order data only.
- Ensure idempotent ledger and outbox writes; validate review decisions and exact approved payload.
- No global public case enumeration. Preserve random case resume tokens and disclose educational scope.
- Run tests with `python -m pytest -q`; record results and remaining manual validation.
- Do not publish to GitHub or deploy without appropriate account authorization.
