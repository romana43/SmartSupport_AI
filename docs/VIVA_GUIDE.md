# Viva and demonstration guide

## What is the project?
SmartSupport AI is an educational customer support system with a LangGraph supervisor coordinating specialized agents. A customer may ask for a refund in natural language (e.g. "money back") or may merely report damage. The system does not assume refund intent.

## Agent responsibilities

- Supervisor: classifies intent with optional LLM and coordinates next execution route using state. Enforces prerequisite policy so a bad LLM proposal cannot directly execute a sensitive operation.
- Order Agent: retrieves the order from SQLite using a lookup tool.
- Policy Agent: compares the claim date to the delivery date and the configured fictional policy.
- Resolution Agent: determines eligible remedies and whether clarification/approval is required.
- Communication Agent: prepares customer messages. The optional LLM provides a polite opener; the verified factual outcome is inserted by the program.
- Human reviewer: approves or rejects an eligible, requested refund with exact amount displayed.
- Refund Tool: records a simulated refund only when explicitly approved and eligible.
- Email Tool: records messages into the simulated outbox.

## Explain the LangGraph implementation

1. Nodes are agents and control/effect steps defined in `workflow.py`.
2. The StateGraph is defined with the custom `SupportState` TypedDict.
3. The supervisor's conditional edges select the next node. Every worker returns control to the supervisor.
4. Shared state holds the complaint, order, policy, choice, approval, receipt and execution events.
5. On an ambiguous complaint, the graph calls `interrupt()` for customer choice. For an eligible requested refund, it calls `interrupt()` for human approval.
6. The checkpointer persists state to SQLite keyed by a stable, random thread ID.
7. `Command(resume=...)` returns the human or customer response to the interrupted node.
8. The separate refund node checks policy and explicit approval again; its durable operation ID prevents duplicate writes. Communication recovers the recorded result and writes the email.

## Suggested live presentation

**Demo A: semantic intent / approval.**
Order 1001: "My headphones arrived damaged. I want my money back." Policy sees 4 days from delivery, permitted within 7. Show awaiting approval, zero refund records, then approve. Show receipt and confirmation outbox.

**Demo B: no explicit refund / customer clarification.**
Order 1001: "My headphones arrived damaged and are not working." Show clarification email and customer choice. Select refund, enter a reviewer rejection reason and reject. Show both emails and no refund.

**Demo C: policy denial.**
Order 1002: damaged product, request refund. 10 days exceeds the 7-day policy. No approval is requested and no refund executed. Show the policy explanation in the customer response.

**Demo D: persistence.**
Begin an eligible case and stop before approving. Copy case code, stop and restart Streamlit using same data directory. Open the code. Approve or reject. This is true checkpoint recovery, not a new computation.

## Common questions

**Does the LLM invent policy?** No. Policy windows are configurable in data/policy.json; Python calculates dates and evaluates the rules.

**What if the model wants to bypass approval?** The supervisor validates its proposal against an independent policy route, and the refund node and tool enforce approval and eligibility.

**Does the app really transfer money/send email?** No. These tools are genuine local side-effect operations that write SQLite records, but their external consequences are intentionally simulated.

**Does the instructor need an API key?** No. Offline mode works without one. In cloud mode the owner configures a key in server secrets and the instructor can use the configured model.

**What if a hosting container is replaced?** Local SQLite is durable on retained storage, not across a host that removes its filesystem; use a durable disk for guaranteed restart/redeploy persistence.
