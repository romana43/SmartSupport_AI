# Case-specific Workflow tab

This update adds a Workflow tab beside Agent activity in every customer case. It derives the route sequence from the actual persisted LangGraph checkpoint history: each supervisor decision saves a step and route; a worker's return checkpoint confirms it completed. The diagram uses the compiled LangGraph topology, with completed nodes/routes in green, interrupted or unfinished work in orange, and unreached/skipped steps in grey. The chronological table preserves repeated visits to the same agent, such as clarification followed by resolution.

The graph is a read-only checkpoint-based view, updated after each run, resume or retry. It is not a live animation of work while a synchronous API call runs. A green Human Approval node means a reviewer has completed the decision, not necessarily approved the refund: check the case status and the refund tool's route. The old Agent activity and overall System info architecture graph remain available. Existing saved cases are supported without migrating the SQLite schema, as long as their checkpoint history is retained.

## Apply
Stop Streamlit (Ctrl+C), then extract the included files into the existing SmartSupport_AI project root, preserving directories and replacing matching files. No new Python dependency or API key configuration is required. Secrets and runtime databases are not included.

Restart:
```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```
Open a new or saved case, then click Workflow. Try an eligible refund (pause, approve/reject), an ambiguous complaint (customer choice), and an invalid order. The diagram shows which nodes actually ran.

## Verification
42 automated tests passed, covering the existing workflow and the new case-specific diagram, pending/approved/rejected routes, repeated visits, invalid orders, checkpoint reopening, and Streamlit tab rendering. A non-blocking dependency deprecation warning was emitted. Pending and rejected diagrams were also rendered locally and visually inspected. Windows browser verification remains with the user.
