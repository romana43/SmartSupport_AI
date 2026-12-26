# Verified test results — 2026-12-24

Environment: Linux, Python 3.12.16, LangGraph 1.3.5, SQLite Checkpointer 3.2.0, Streamlit 1.68.0, httpx 0.28.1, pytest 9.2.0.

Command: `python -m pytest -q`

**25 passed, 1 warning in 15.23s.** The warning is third-party anyio/pytest API deprecation, not a failed test.

| Test | Result |
|---|---|
| Money-back language, exact reviewed amount, refund confirmation email | PASS |
| Rejection reason required, no critical tool, rejection email | PASS |
| Damage without requested remedy, clarification then refund review | PASS |
| Clarification then replacement without refund | PASS |
| Customer cancels | PASS |
| 10-day late refund ineligible, no approval or tool | PASS |
| Wrong item replacement | PASS |
| Change-of-mind unused rule | PASS |
| Defect warranty repair | PASS |
| Unknown order / missing information | PASS |
| Order ID extraction | PASS |
| Inclusive date boundary and negative date | PASS |
| Configurable policy window | PASS |
| Negated or ambiguous refund intent | PASS |
| Reopen saved case, isolate sessions | PASS |
| Separate CLI processes persist and resume | PASS |
| Duplicate resume / tool idempotency / authorization and exact amount | PASS |
| Invalid input and decisions | PASS |
| Semantic LLM mock, unsafe supervisor route constrained | PASS (mock) |
| Model error explicit fallback | PASS (mock) |
| Streamlit approval | PASS (AppTest) |
| Streamlit new session opens code, rejects with reason | PASS (AppTest) |
| Streamlit customer choice → approval pause | PASS (AppTest) |
| Groq HTTP request/response integration | PASS (mock transport) |
| Ollama HTTP request/response integration | PASS (mock transport) |

Also verified: Python source compilation, actual Streamlit HTTP health endpoint returning 200, graph export from compiled graph, actual three-case demonstration evidence in DEMO_EVIDENCE.json. Full browser screenshot could not be captured because the environment's Chromium executable is missing; Streamlit AppTest user interactions passed.

Real Groq inference and local Ollama model inference have not been run (no credentials or running local model available). Windows verification and actual public GitHub/Streamlit deployment are pending. All tests use fictional data; no real payments/email or shipment occurred.
