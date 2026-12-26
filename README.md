### 2025-MS-AI-01__Momena Mahnoor
### 2025-MS-AI-05__Aqsa Ilyas
### 2025-MS-AI-26__Romana Afzal


# SmartSupport AI
### Supervisor-based LangGraph Multi-Agent System with Human-in-the-Loop

An online store's customer support and refund workflow. The system identifies the customer's intent, verifies order information, checks a configurable refund policy, chooses a resolution, requests customer clarification if necessary, and pauses for human approval before executing a critical tool/simulated refund. It then prepares and records the corresponding customer email.

## What the Project implements

| Requirement | Actual implementation |
|---|---|
| LangGraph supervisor-based workflow | `StateGraph(SupportState)` in `support_app/workflow.py`; conditional routing via supervisor; workers return to supervisor |
| Multi-agent system | Supervisor, Order, Policy, Resolution and Communication agents; separate customer and reviewer nodes |
| Custom shared state | `SupportState` TypedDict, structured intent/order/policy/resolution, approval/receipt, event reducer |
| Persistent checkpointing | `SqliteSaver.from_conn_string` plus stable case/thread code; checkpoint is reopened each operation |
| Manual approval interruptions | `interrupt()` in human approval node; also a customer-reply interrupt for ambiguous requests |
| Critical execution | A separate, guarded and idempotent simulated refund LangChain tool, never directly accessible by the LLM |
| Resume | `Command(resume=...)`, including after process restart if the SQLite files are retained |
| Web app | Streamlit; case intake, sample scenarios, policy evidence, approval, outbox, ledger and full execution log |

## Architecture

```mermaid
flowchart TD
    START([START]) --> S[Supervisor]
    S -->|verify order| O[Order Agent]
    S -->|evaluate policy| P[Policy Agent]
    S -->|choose resolution| R[Resolution Agent]
    S -->|prepare and record response| C[Communication Agent]
    S -->|need customer preference| K[Customer choice interrupt]
    S -->|eligible and requested refund| H[Human approval interrupt]
    S -->|approved only| T[Guarded simulated refund tool]
    S -->|completed| F[Finish]
    O --> S
    P --> S
    R --> S
    C --> S
    K -->|Command resume| S
    H -->|approve or reject| S
    T --> S
    F --> END([END])
    S -. checkpoints .-> DB[(SQLite checkpoints)]
    O -. lookup .-> STORE[(SQLite demo store)]
    T -. write .-> STORE
    C -. simulated email .-> STORE
```

The graph is dynamically routed by the supervisor; no refund occurs solely because an LLM suggests one. The LLM (optional) interprets intent and proposes a route, while deterministic prerequisites independently validate each route. Policy calculations use Python dates and a versioned JSON ruleset. Human decisions are actual LangGraph interrupts, and the tool rechecks authorization and amount.

## 1. Agent engines

- **Offline demo**: works without any API key, model download or Internet access at runtime. It transparently uses deterministic classification and template emails; it does not pretend to be live AI. It still executes the real LangGraph graph, SQLite checkpoints, approval interrupts, tools and emails.  
- **Groq cloud LLM**   
- **Ollama (optional local)**

## 2. Try the actual workflow

The app defaults the simulation date to **24 Dec 2026**, matching the fictional sample catalog. This makes test outcomes reproducible regardless of deployment date. You can change the simulation date in the form.

| Sample | Order | Expected result |
|---|---|---|
| "My headphones arrived damaged. I want my money back." | 1001 | 4 days after delivery; eligible; pause for reviewer |
| "My headphones arrived damaged and are not working." | 1001 | No explicit remedy; clarification email; pause for customer's selection |
| Damaged product after 10 days | 1002 | Ineligible; policy email; no refund |
| Wrong product; replacement requested | 1003 | Record replacement request and response; not a shipment |
| Changed mind, unused item | 1004 | Exactly 14 days; eligible refund; manual review |
| Manufacturing defect after 30 days | 1005 | Warranty repair assessment; no refund |
| Changed mind, used item | 1006 | Ineligible; no refund |
| Unknown order | 9999 | Ask for valid order information |

For an eligible refund:
1. Enter the complaint, choose a sample order and start.
2. Review Order Agent, Policy Agent and Resolution Agent results.
3. The graph pauses; the ledger is empty.
4. Copy the private case code. Close the browser or stop the server, then run the app again with the same data directory. Open the case using that code.
5. Approve the refund; inspect the exact amount, receipt and customer confirmation email.
6. Start another case and reject it with a reason. Inspect rejection email and empty ledger.
7. Try the unclear complaint, choose refund as the simulated customer, then approve or reject. The clarification and final email are both recorded.


## 3. Policy and simulated data

`data/policy.json` defines the fictional policy windows explicitly:
- Damaged or wrong item: up to 7 days (inclusive).
- Change of mind: up to 14 days, unused product required.
- Manufacturing defect: refund/replacement within 7 days; otherwise repair assessment within the order's warranty.
- Invalid or missing order and vague complaints require more information.

The store initially seeds `runtime/support.sqlite` from `data/orders.json`. SQLite order amounts, dates and attributes are authoritative. The LLM cannot create or modify policy. To change the policy, edit `policy.json` and increment its version. Existing evaluated cases retain their checkpointed policy snapshot; new cases use new rules. Date math is deterministic.


## 4. Persistent state and safety

- `runtime/checkpoints.sqlite`: LangGraph thread checkpoints, interrupts, state and trace.
- `runtime/support.sqlite`: order catalog, simulated ledger and email outbox.
- Each case has a random 32-character identifier. This acts as a private demo resume token. No global session browser is exposed. If you retain the SQLite files, the same code resumes across process restarts.
- One simulated refund per case; repeat execution uses an idempotent operation identifier. Independent cases can reuse sample orders because each is a separate simulation.
- The app assumes one trusted reviewer per case, serializes workflow operations within a single server process and is not an authenticated financial system. Use fictional data only and do not share private case codes.
- Community Cloud is useful for the live demonstration, but its local filesystem is not a guaranteed durable production volume; redeployment or replacement may reset runtime files. For guaranteed long-term cloud persistence use a host with a durable disk mounted at `SUPPORT_DATA_DIR` (or migrate to a durable Redis/Postgres checkpoint store). Local restart persistence is tested using SQLite.


## 5. Project files

- `app.py`: Streamlit UI
- `cli.py`: process-independent demonstrator
- `support_app/state.py`: custom state schema
- `support_app/agents.py`: supervisor, workers, decision and communication logic
- `support_app/workflow.py`: real StateGraph, LangGraph interrupts and critical refund boundary
- `support_app/service.py`: SQLite persistence, thread IDs, resume/retry
- `support_app/store.py`: local tools, order database, idempotent simulated ledger and outbox
- `support_app/policy.py`: deterministic policy evaluator
- `support_app/llm.py`: optional Groq/Ollama model transport and conservative offline classifier
- `tests/`: functional, failure, safety, restart, UI tests
- `docs/`: specification, generated graph, verified three-case evidence, test results, viva guide and handover


## 6. References
- LangGraph persistence: https://docs.langchain.com/oss/python/langgraph/persistence
- LangGraph interrupts: https://docs.langchain.com/oss/python/langgraph/interrupts
- Streamlit deployment: https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy
- Streamlit secrets: https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management
- Groq API: https://console.groq.com/docs/api-reference
