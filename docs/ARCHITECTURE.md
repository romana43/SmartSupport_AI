# Architecture specification

- A typed StateGraph holds complaint, order, simulated date, intent, policy snapshot, resolution, approval, receipt, and an append-only event reducer.
- The supervisor uses optional LLM classification and next-node proposals, constrained by deterministic workflow prerequisites. Offline fallback is explicitly identified.
- Conditional edges route Order, Policy, Resolution, Communication, customer_choice, human_approval, refund_tool, and finish. Every worker returns to supervisor.
- Order Agent calls a LangChain local SQLite lookup tool; Policy Agent calls the deterministic, versioned policy evaluator with date arithmetic; Resolution Agent chooses valid outcome rather than silently assuming intent.
- A clarification email is recorded before a dedicated customer-choice interrupt. Approval is another interrupt with reviewed exact amount. No mutating side effect precedes either interrupt inside its node.
- SqliteSaver persists by unique case/thread ID. Resume uses Command(resume=...) and the same ID.
- Refund node verifies eligibility and approval; a separate LangChain simulation tool verifies flags, order amount and unique case ID. The model cannot call it directly.
- Communication Agent builds accurate outcome messages from verified state, optional LLM courtesy opener; simulated email tool deduplicates by case and message kind.
- Streamlit UI and CLI use a common service. Random case codes permit reopening; no public global listing. Local filesystem retention required for checkpoint durability.
- Optional server-side Groq or local Ollama; no API key stored in checkpoints or source. Offline mode is safe and transparent.
