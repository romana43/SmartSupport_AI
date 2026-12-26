"""SmartSupport AI — dashboard frontend for the existing LangGraph backend."""
from datetime import date
from html import escape
from uuid import uuid4
import os
import streamlit as st
from support_app.service import SupportService, DEMO_DATE
from support_app.llm import ModelClient
from support_app.policy import load_policy
from support_app.graph_view import graph_dot, checkpoint_trace, NODE_VIEW

st.set_page_config(page_title="SmartSupport AI | Support Desk",page_icon="🎧",layout="wide",
                   initial_sidebar_state="collapsed")

def setting(key, default=""):
    val=os.environ.get(key)
    if val is not None: return val
    try: return str(st.secrets.get(key,default))
    except Exception: return default

svc=SupportService(client=ModelClient(setting("GROQ_API_KEY"),setting("GROQ_MODEL","openai/gpt-oss-20b"),
                                     setting("OLLAMA_MODEL"),setting("OLLAMA_URL","http://localhost:11434")))

# Configuration stays on the server; visitors never need to select a provider or enter credentials.
engines=svc.client.configured()
engine="groq" if "groq" in engines else "ollama" if "ollama" in engines else "demo"

st.markdown("""
<style>
.block-container {max-width:1180px;padding:2rem 2.35rem 3rem}
[data-testid="stSidebar"] {display:none}
[data-testid="collapsedControl"] {display:none}
[data-testid="stToolbar"] {visibility:hidden}
[data-testid="stHeader"] {background:transparent}
h1,h2,h3 {letter-spacing:-.025em}
.stTabs [data-baseweb="tab-list"] {gap:1.1rem; border-bottom:1px solid #dbe3ed}
.stTabs [data-baseweb="tab"] {padding:12px 3px 13px; font-weight:650}
.stTabs [data-baseweb="tab-highlight"] {background:#2563eb}
[data-testid="stVerticalBlockBorderWrapper"] {border-color:#dfe7f0;border-radius:14px}
[data-testid="stCaptionContainer"] {line-height:1.45}
[data-testid="stTextArea"] textarea {line-height:1.55}
[data-testid="stButton"] button,[data-testid="stFormSubmitButton"] button {border-radius:9px;min-height:42px}
.ss-header {display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:14px;padding:19px 24px;background:#13243c;border-radius:16px;color:#fff;margin:0 0 7px}
.ss-brand {display:flex;align-items:center;gap:13px}
.ss-logo {display:grid;place-items:center;flex-shrink:0;width:44px;height:44px;border-radius:12px;background:#3b82f6;font-size:24px;font-weight:750}
.ss-name {font-size:22px;font-weight:760;letter-spacing:-.6px;line-height:1.2}
.ss-tag {font-size:13px;color:#bdcce0;margin-top:4px}
.ss-env {font-size:12px;line-height:1.35;text-align:right;color:#d5e2f4;background:#203854;padding:8px 11px;border-radius:8px}
.ss-grid {display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:6px 0 15px}
.ss-metric {border:1px solid #dce5ef;background:#fff;border-radius:12px;padding:15px 16px;min-width:0}
.ss-key {font-size:12px;color:#64748b;font-weight:600;margin-bottom:7px}
.ss-value {font-size:19px;line-height:1.25;font-weight:730;overflow-wrap:anywhere;color:#1a2f48;letter-spacing:-.3px}
.ss-value.good {color:#087d57}
.ss-value.wait {color:#bc740e}
.ss-value.bad {color:#b45309}
.ss-step {display:flex;align-items:flex-start;gap:13px;margin:13px 0;padding:12px 13px;border:1px solid #e0e7ef;border-radius:10px;background:#fff}
.ss-number {display:flex;align-items:center;justify-content:center;width:28px;height:28px;border-radius:8px;background:#e5efff;color:#2155b7;font-weight:750;flex-shrink:0}
.ss-step-title {color:#1a2f48;font-weight:700;font-size:14px;line-height:1.45}
.ss-step-detail {font-size:13px;line-height:1.45;color:#64748b;margin-top:3px}
.ss-log {display:flex;gap:12px;border-bottom:1px solid #e5eaf1;padding:10px 0}
.ss-dot {background:#dceafc;color:#1d4ed8;border-radius:50%;min-width:27px;height:27px;display:flex;align-items:center;justify-content:center;font-size:12px;font-weight:700}
.ss-log-name {font-size:13px;font-weight:700;color:#1d344f}
.ss-log-detail {font-size:13px;color:#526174;line-height:1.45;overflow-wrap:anywhere;margin-top:2px}
@media(max-width:900px){.ss-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.block-container{padding:1.4rem 1.2rem 2rem}}
@media(max-width:480px){.ss-grid{grid-template-columns:1fr 1fr;gap:8px}.ss-metric{padding:10px}.ss-value{font-size:16px}.ss-header{padding:16px}.ss-env{text-align:left}.block-container{padding:1.2rem .9rem 2rem}}
</style>
<div class="ss-header">
  <div class="ss-brand"><div class="ss-logo">S</div><div><div class="ss-name">SmartSupport AI</div><div class="ss-tag">Customer support &amp; refund management</div></div></div>
  <div class="ss-env">Training workspace<br>Simulated refunds &amp; emails</div>
</div>
""",unsafe_allow_html=True)

PRESETS={
 "Damaged product — money back":("1001","My headphones arrived damaged. I want my money back."),
 "Damaged product — remedy not specified":("1001","My headphones arrived damaged and are not working."),
 "Late refund request":("1002","My Bluetooth speaker arrived damaged. I want a refund."),
 "Wrong item — replacement":("1003","I received the wrong product. Please send a replacement."),
 "Changed mind — unused item":("1004","I changed my mind. Please return my payment."),
 "Defect — warranty repair":("1005","My computer mouse stopped working. Can you fix it?"),
 "Used item — change of mind":("1006","I no longer need this travel bag. I want my money back."),
 "Unknown order":("9999","My product arrived damaged. Please refund me."),
 "Custom complaint":("","")
}
if "case_codes" not in st.session_state: st.session_state.case_codes=[]
if "active_case" not in st.session_state: st.session_state.active_case=""
if "page_nav" not in st.session_state: st.session_state.page_nav="Support desk"
if st.session_state.pop("_goto_desk",False): st.session_state.page_nav="Support desk"

def remember(code):
    if code not in st.session_state.case_codes:
        st.session_state.case_codes=[code]+st.session_state.case_codes[:19]
    st.session_state.active_case=code

def goto_desk():
    st.session_state["_goto_desk"]=True
    st.rerun()

def open_case(raw):
    try:
        code=raw.strip().lower()
        if not svc.snapshot(code)["values"]: raise ValueError()
        remember(code)
        return True
    except Exception:
        st.error("Invalid or unknown case code.")
        return False

status_labels={"awaiting_approval":"Awaiting approval","awaiting_customer":"Awaiting customer","completed":"Completed","running":"In progress"}
outcome_labels={"refunded":"Refund approved","rejected":"Refund rejected","ineligible":"Ineligible under policy","information_required":"More information required","replacement_requested":"Replacement requested","repair_requested":"Repair requested","cancelled":"Customer cancelled"}

def metric_grid(s):
    o=s.get("order") or {}; p=s.get("policy") or {}
    current=s.get("status","running")
    label=status_labels.get(current,current)
    if current=="completed": label=outcome_labels.get(s.get("outcome"),"Completed")
    tone="wait" if current.startswith("awaiting") else "good" if s.get("outcome")=="refunded" else ""
    cards=[("Case status",label,tone),
           ("Order value",f"PKR {o['amount_pkr']:,}" if o else "—",""),
           ("Days since delivery",str(p.get("age_days")) if p.get("age_days") is not None else "—",""),
           ("Refund eligibility",("Pending verification" if s.get("outcome")=="information_required" else "Eligible" if p["refund_eligible"] else "Not eligible") if p else "—",
            "wait" if s.get("outcome")=="information_required" else "good" if p.get("refund_eligible") else "bad" if p else "")]
    st.markdown('<div class="ss-grid">'+''.join(
        '<div class="ss-metric"><div class="ss-key">'+escape(k)+'</div><div class="ss-value '+t+'">'+escape(v)+'</div></div>'
        for k,v,t in cards)+'</div>',unsafe_allow_html=True)

def steps_panel():
    st.subheader("How the case is handled")
    steps=[("Understand","Supervisor interprets the customer's complaint and requested remedy."),
           ("Verify","Order and Policy agents check the actual purchase, delivery date and return window."),
           ("Resolve","Resolution Agent requests clarification or sends eligible refunds for human approval."),
           ("Communicate","The outcome is recorded, and a matching customer email appears in the Outbox.")]
    st.markdown("".join(f'<div class="ss-step"><div class="ss-number">{i}</div><div><div class="ss-step-title">{escape(n)}</div><div class="ss-step-detail">{escape(d)}</div></div></div>' for i,(n,d) in enumerate(steps,1)),unsafe_allow_html=True)

def show_policy():
    rules=load_policy()
    st.subheader("Store policy")
    st.caption("Fictional store · Version "+rules["version"]+" · All time windows are inclusive.")
    st.table([
        {"Issue":"Damaged","Rule":f'{rules["damaged_days"]} days',"Remedies":"Refund / replacement"},
        {"Issue":"Wrong item","Rule":f'{rules["wrong_item_days"]} days',"Remedies":"Refund / replacement"},
        {"Issue":"Changed mind","Rule":f'{rules["change_mind_days"]} days; unused item required' if rules["change_mind_requires_unused"] else f'{rules["change_mind_days"]} days',"Remedies":"Refund"},
        {"Issue":"Manufacturing defect","Rule":f'{rules["defect_refund_days"]} days; later within warranty',"Remedies":"Refund / replacement; warranty repair assessment"},
    ])
    st.subheader("Sample orders")
    st.dataframe([{k:v for k,v in row.items() if k not in ("email","customer")} for row in svc.store.orders()],hide_index=True,width="stretch")
    st.caption("Default simulation date: 24 December 2026. To change the fictional return policy, edit data/policy.json.")

def show_system():
    st.subheader("System architecture")
    st.write("LangGraph StateGraph · Conditional supervisor routing · SQLite checkpoints · Human approval interrupts")
    mode={"demo":"Offline rule-based demonstration","groq":"Configured Groq model","ollama":"Configured local Ollama model"}[engine]
    st.write("**Configured reasoning mode:** "+mode)
    st.caption("Model credentials are managed on the server. No visitor credentials are required. Offline mode is deterministic; live LLM inference is used only when configured.")
    with svc.graph() as compiled:
        graph=compiled.get_graph()
        dot=graph_dot(graph)
        mermaid=graph.draw_mermaid()
    st.graphviz_chart(dot,width="stretch",alt="Compiled LangGraph architecture with conditional supervisor routes, worker return edges, customer choice, human approval and guarded refund tool.")
    st.caption("Blue dashed arrows: conditional routing selected by the supervisor. Solid arrows: worker return to supervisor or start/end transitions. Orange: human/customer interrupts. Green: critical refund tool.")
    st.subheader("How the supervisor chooses the next agent")
    st.table([
        {"State condition":"Order not checked","Next node":"Order Agent"},
        {"State condition":"Policy not evaluated","Next node":"Policy Agent"},
        {"State condition":"Resolution not selected, or customer has responded","Next node":"Resolution Agent"},
        {"State condition":"Clarification or final response is needed","Next node":"Communication Agent"},
        {"State condition":"Waiting for customer preference","Next node":"Customer Choice (interrupt)"},
        {"State condition":"Eligible refund requires reviewer decision","Next node":"Human Approval (interrupt)"},
        {"State condition":"Approved refund, receipt not yet recorded","Next node":"Refund Tool"},
        {"State condition":"Final response recorded","Next node":"Finish"},
    ])
    with st.expander("Actual LangGraph Mermaid source"):
        st.code(mermaid,language="mermaid")

def show_case_workflow(tid):
    st.subheader("Actual case workflow")
    try:
        with svc.graph() as compiled:
            graph=compiled.get_graph()
            trace=checkpoint_trace(compiled.get_state_history(svc.config(tid)))
        dot=graph_dot(graph,trace)
    except Exception:
        st.warning("The saved workflow trace could not be read. Agent activity remains available.")
        return
    st.graphviz_chart(dot,width="stretch",alt="Actual saved case workflow: completed nodes in green, unfinished nodes in orange, unvisited nodes in grey.")
    st.caption("Green: completed. Orange: waiting or unfinished. Grey: not reached yet, or skipped in a completed case. Dashed arrows: supervisor routes. Solid arrows: worker returns or start/end edges.")
    st.subheader("Routing sequence")
    decisions=trace["decisions"]
    if not decisions:
        st.caption("No supervisor routing decision has been saved yet.")
        return
    st.table([
        {"Step":d["step"],"Supervisor routes to":NODE_VIEW.get(d["route"],(d["route"],))[0].split("\n",1)[0],
         "Checkpoint status":d["status"]}
        for d in decisions
    ])
    st.caption("Read from this case's SQLite checkpoint history; updates after each completed run, resume or retry.")

def resume_panel():
    with st.expander("Resume a saved case",expanded=False):
        st.caption("Use your private case code to recover a checkpoint, even after restarting the app.")
        code=st.text_input("Case code",placeholder="Paste the 32-character case code",key="resume_code")
        if st.button("Open saved case",type="secondary",width="stretch"):
            if open_case(code):
                goto_desk()

def show_intake():
    st.markdown("#### New customer case")
    st.caption("Choose an example or write your own fictional customer complaint.")
    left,right=st.columns([1.15,1],gap="large")
    with left:
        with st.container(border=True):
            preset=st.selectbox("Example scenario",list(PRESETS))
            with st.form("case-intake"):
                first,second=st.columns([1,1])
                order_id=first.text_input("Order ID",value=PRESETS[preset][0],key="order_"+preset)
                claim_date=second.date_input("Complaint date",value=date.fromisoformat(DEMO_DATE),key="date_"+preset)
                claimed_product=st.text_input("Originally ordered product (optional)",placeholder="e.g. Wireless headphones",key="product_"+preset)
                complaint=st.text_area("Customer email / complaint",value=PRESETS[preset][1],height=155,key="complaint_"+preset)
                started=st.form_submit_button("Start AI workflow",type="primary",width="stretch")
            if started:
                code=uuid4().hex
                try:
                    with st.spinner("Processing customer case…"):
                        svc.start(complaint,order_id,claim_date.isoformat(),engine,code,claimed_product=claimed_product)
                    remember(code)
                    st.rerun()
                except Exception as exc:
                    try:
                        if svc.snapshot(code)["values"]: remember(code)
                    except Exception: pass
                    st.error(str(exc) if isinstance(exc,ValueError) else "Workflow stopped. Reopen the case and retry if a checkpoint was saved.")
        resume_panel()
    with right:
        steps_panel()
        st.caption("All orders and customer details are fictional. No real payment or email is sent.")

def show_case(tid):
    try: snap=svc.snapshot(tid)
    except Exception:
        st.error("Unable to reopen this case.")
        return
    s=snap["values"]
    if not s:
        st.warning("Case checkpoint is not available.")
        return
    order=s.get("order") or {}; p=s.get("policy") or {}
    head,action=st.columns([3,1])
    head.markdown(f"#### Case {tid[:8].upper()}")
    if action.button("+ New case",width="stretch",key="new_case"):
        st.session_state.active_case=""
        st.rerun()
    metric_grid(s)
    if s.get("engine_warning"): st.warning(s["engine_warning"])
    if snap["pending"]:
        pending=snap["pending"][0]
        if pending["kind"]=="customer_choice":
            with st.container(border=True):
                st.subheader("Customer reply required")
                st.warning("The customer has not chosen a remedy. No refund has been initiated.")
                st.caption("A request for clarification is already in the Email outbox.")
                choice=st.radio("Simulate customer response",pending["options"],format_func=lambda x:x.title(),horizontal=True)
                if st.button("Submit customer choice",type="primary",width="stretch"):
                    try:
                        with st.spinner("Resuming saved case…"): svc.resume(tid,{"choice":choice})
                        st.rerun()
                    except Exception: st.error("Unable to resume the saved customer choice.")
        else:
            with st.container(border=True):
                st.subheader("Review refund request")
                st.warning("Human approval required — the refund tool has not executed.")
                st.markdown(f"**PKR {pending['amount_pkr']:,}** · {pending['product']} · Order #{pending['order_id']}")
                st.caption(pending["policy_reason"])
                reason=st.text_input("Rejection reason (required to reject)",max_chars=500,key="reason_"+tid)
                a,b=st.columns(2)
                approve=a.button("Approve simulated refund",type="primary",width="stretch")
                reject=b.button("Reject refund",disabled=not reason.strip(),width="stretch")
                if approve or reject:
                    try:
                        with st.spinner("Resuming saved case…"):
                            svc.resume(tid,{"decision":"approve" if approve else "reject","reason":reason})
                        st.rerun()
                    except Exception: st.error("Unable to complete decision. See status and retry if necessary.")
    elif snap["next"]:
        st.warning("The case has unfinished work.")
        if st.button("Retry from checkpoint"):
            try: svc.retry(tid); st.rerun()
            except Exception: st.error("Retry could not complete.")
    else:
        outcome=s.get("outcome","")
        if outcome=="refunded": st.success(f"Simulated refund recorded. Receipt: {s['receipt']}. Confirmation email is in Outbox.")
        elif outcome=="rejected": st.warning("Refund rejected. No refund tool executed; rejection email recorded.")
        elif outcome=="ineligible": st.warning("Policy ineligible. No refund tool executed; policy response recorded.")
        elif outcome=="information_required": st.warning("More information required — refund not assessed. A clarification email is in Outbox.")
        else: st.success(outcome_labels.get(outcome,"Completed")+". Customer response recorded.")
    tabs=st.tabs(["Case overview","Email outbox","Agent activity","Workflow","Refund ledger"])
    with tabs[0]:
        l,r=st.columns(2,gap="medium")
        with l:
            with st.container(border=True):
                st.subheader("Customer message")
                st.text(s["complaint"])
                st.caption("Complaint date: "+s["complaint_date"])
                if s.get("intent"):
                    st.write("**Issue:**",s["intent"]["complaint_type"].replace("_"," ").title())
                    st.write("**Requested remedy:**",(s.get("choice") or s["intent"]["remedy"]).title())
        with r:
            with st.container(border=True):
                st.subheader("Order & policy assessment")
                if order:
                    st.write(f"**Order #{order['order_id']}** — {order['product']}")
                    st.write("**Delivered:**",order["delivered"])
                else: st.write("No verified order.")
                if s.get("validation"):
                    validation=s["validation"]
                    if validation["status"] in ("order_conflict","product_mismatch","product_unclear","not_found"):
                        st.warning(validation["reason"])
                    elif validation["status"]=="matched": st.caption("Product validation: matched.")
                if p:
                    st.write(p["reason"])
                    st.write("**Available remedies:**",", ".join(p["options"]) or "None")
                if s.get("resolution"): st.caption(s["resolution"]["explanation"])
    with tabs[1]:
        records=svc.store.outbox(tid)
        if not records: st.caption("No outgoing email yet.")
        for email in records:
            with st.container(border=True):
                st.markdown("**"+email["subject"]+"**")
                st.caption("To: "+email["recipient"]+"  ·  "+email["kind"].title()+"  ·  Simulated")
                st.text(email["body"])
    with tabs[2]:
        events=s.get("events",[])
        st.markdown("".join(f'<div class="ss-log"><div class="ss-dot">{i}</div><div><div class="ss-log-name">{escape(e["agent"])}</div><div class="ss-log-detail">{escape(e["detail"])}</div></div></div>' for i,e in enumerate(events,1)),unsafe_allow_html=True)
    with tabs[3]:
        show_case_workflow(tid)
    with tabs[4]:
        rows=svc.store.refunds(tid)
        if rows: st.dataframe(rows,hide_index=True,width="stretch")
        else: st.caption("No refund recorded. Explicit approval is required before the critical tool executes.")
    with st.expander("Case checkpoint and recovery"):
        st.caption("Save this private code to reopen the same case after restarting. The SQLite files must be retained.")
        st.code(tid,language=None)
        st.caption("State: "+s.get("status","")+" · Actual execution mode: "+("Live LLM + verified policy routing" if s.get("active_engine")!="demo" else "Offline demo"))

# Native Streamlit navigation remains responsive; no sidebar and no visible API selector.
nav=st.segmented_control("Navigation",["Support desk","Case history","Policy & orders","System info"],
                          key="page_nav",required=True,label_visibility="collapsed",width="stretch") or "Support desk"
st.divider()
if nav=="Support desk":
    if st.session_state.active_case:
        show_case(st.session_state.active_case)
        resume_panel()
    else:
        show_intake()
elif nav=="Case history":
    st.subheader("Your recent cases")
    st.caption("Only cases opened in this browser session are listed. Reopen any saved case using its private code.")
    for code in st.session_state.case_codes:
        try: s=svc.snapshot(code)["values"]
        except Exception: continue
        if not s: continue
        with st.container(border=True):
            a,b=st.columns([3,1])
            a.markdown(f"**Case {code[:8].upper()}**")
            a.caption(status_labels.get(s.get("status"),s.get("status",""))+" · "+s.get("complaint","")[:150])
            if b.button("Open case",key="recent_"+code,width="stretch"):
                remember(code)
                goto_desk()
    if not st.session_state.case_codes: st.caption("No cases opened yet.")
    resume_panel()
elif nav=="Policy & orders": show_policy()
else: show_system()
