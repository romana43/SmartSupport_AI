# Groq routing reliability update

Apply over the existing SmartSupport_AI folder. Stop Streamlit, extract the ZIP into the project root, and replace the included files. Your .streamlit/secrets.toml and runtime SQLite databases are not included or overwritten. No new dependency is required.

The previous workflow could successfully classify a complaint using Groq but switch the entire case to demo mode when any later routing request failed. This update:
- Uses live classification and one optional model routing proposal after resolution planning. Mandatory prerequisite and approval routes remain enforced by the LangGraph supervisor.
- Increases the GPT-OSS output budget and uses low reasoning effort.
- Keeps verified language interpretation and later live email acknowledgement available if the optional routing call fails.
- Logs safe categories of errors without exposing credentials, customer text or raw provider responses. A classification failure still activates the conservative offline fallback.
- Displays the actual fallback reason in the UI and records live classification and accepted email acknowledgements in agent activity.

Restart from PowerShell in the project folder:
```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```
Start a new case (old checkpoints retain their original execution history). Open Agent activity and look for "Live LLM intent classification succeeded." In the checkpoint expander, the engine should be "Live LLM + verified policy routing" if classification succeeds. If an optional LLM request fails, use its displayed safe diagnostic to identify the next step. A live test with your own Groq configuration is still required.

## Verification
35 automated tests passed, including simulated HTTP 429 during supervisor routing, email-model failure, unsafe proposed refund routes, approval interruption, rejection, SQLite persistence, duplicate protection, UI tests and mocked GPT-OSS transport. A non-blocking pytest dependency deprecation warning was emitted. No real Groq API request, email or payment was executed during these tests.
