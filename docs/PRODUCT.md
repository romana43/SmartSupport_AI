# Product specification

**Goal:** demonstrate a supervisor-based multi-agent LangGraph system for fictional customer support, including deterministic store policy, clarification and critical refund approval.

**Input:** fictional complaint, known sample order ID (or extracted ID), reproducible complaint simulation date, agent engine.
**Output:** detected issue and intent, verified order, policy result, resolution, approval or rejection, simulated refund receipt if approved, simulated customer emails and audit trail.
**User:** student and instructor, testing an educational public web demo using fictional orders.
**Scope:** order lookup, configurable deterministic policy, LLM-assisted interpretation/routing/communication when configured, offline mode, LangGraph persistence, customer and human interrupts, guarded refund and email tools, Streamlit, CLI, source distribution and deployment instructions.
**Excluded:** actual money transfer, real email, replacement shipment, production authentication, customer PII, payment credentials and guaranteed durability on ephemeral hosting.
**Success:** tests and manual demonstration show distinct paths, genuine SQLite checkpoints after restart and critical tool execution only after eligibility and approval.
