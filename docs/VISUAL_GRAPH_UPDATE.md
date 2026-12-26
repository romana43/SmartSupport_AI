# Visual graph update (after Groq routing fix)

The System info tab now draws a native Graphviz diagram based directly on the compiled LangGraph nodes and edges. Blue dashed paths are the supervisor's conditional edges, solid paths are return/start/end edges, orange boxes are interrupts, and green is the guarded simulated refund tool. The routing table explains the actual state conditions and the original Mermaid source is still available in an expander.

## Apply
Stop Streamlit with Ctrl+C. Extract this archive into the existing SmartSupport_AI project root, preserving the included folder structure and replacing matching files. No new package or API configuration is required with the project's existing Streamlit 1.68.0. Neither the secrets file nor the runtime database is included or changed.

Restart:
```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open System info. A local preview of the compiled network is also included at docs/graph_preview.png for viva practice.

## Verification
37 automated tests passed (one non-blocking pytest dependency deprecation warning). The graph consistency test checks that every compiled node and edge is reflected in the DOT visualization; the Streamlit test checks the Graphviz element in System info. The DOT diagram was rendered locally with Graphviz and visually checked. The Windows browser display has not yet been manually verified. No workflow, API, refund or email behavior was changed.
