from pathlib import Path
import subprocess,sys,json
import pytest
from support_app.service import SupportService,DEMO_DATE
from support_app.policy import evaluate,load_policy
from support_app.llm import ModelClient,offline_intent

BASE=Path(__file__).resolve().parents[1]
REFUND="My headphones arrived damaged. I want my money back."
DAMAGE="My headphones arrived damaged and are not working."

@pytest.fixture
def svc(tmp_path): return SupportService(tmp_path,ModelClient())
def start(svc,complaint=REFUND,order="1001",**kw): return svc.start(complaint,order,**kw)

def test_semantic_money_back_and_approval(svc):
    code=start(svc); snap=svc.snapshot(code)
    assert snap["values"]["intent"]["remedy"]=="refund"
    assert snap["values"]["policy"]["age_days"]==4
    assert snap["pending"][0]["kind"]=="human_approval"
    assert snap["pending"][0]["amount_pkr"]==5000
    assert not svc.store.refunds(code) and not svc.store.outbox(code)
    end=svc.resume(code,{"decision":"approve"})
    assert end["values"]["outcome"]=="refunded" and end["values"]["status"]=="completed"
    assert not end["next"] and not end["pending"]
    [refund]=svc.store.refunds(code)
    assert refund["amount_pkr"]==5000
    [email]=svc.store.outbox(code)
    assert "5,000" in email["body"] and refund["receipt"] in email["body"]
    assert "No real funds" in email["body"]

def test_rejection_reason_required_and_email(svc):
    code=start(svc)
    with pytest.raises(ValueError): svc.resume(code,{"decision":"reject","reason":""})
    assert svc.snapshot(code)["pending"]
    end=svc.resume(code,{"decision":"reject","reason":"Evidence of damage not provided."})
    assert end["values"]["outcome"]=="rejected"
    assert not svc.store.refunds(code)
    [email]=svc.store.outbox(code)
    assert "Evidence of damage not provided." in email["body"]
    assert "No refund was processed" in email["body"]

def test_damage_only_clarifies_then_refund(svc):
    code=start(svc,DAMAGE); snap=svc.snapshot(code)
    assert snap["values"]["intent"]["remedy"]=="unspecified"
    assert snap["pending"][0]["kind"]=="customer_choice"
    assert snap["pending"][0]["options"]==["refund","replacement","cancel"]
    assert not svc.store.refunds(code)
    [email]=svc.store.outbox(code)
    assert "prefer" in email["body"] and email["kind"]=="clarification"
    after=svc.resume(code,{"choice":"refund"})
    assert after["pending"][0]["kind"]=="human_approval"
    assert not svc.store.refunds(code)
    svc.resume(code,{"decision":"approve"})
    assert len(svc.store.refunds(code))==1
    assert len(svc.store.outbox(code))==2

def test_damage_only_replacement(svc):
    code=start(svc,DAMAGE)
    final=svc.resume(code,{"choice":"replacement"})
    assert final["values"]["outcome"]=="replacement_requested"
    assert not final["pending"]
    assert not svc.store.refunds(code)
    assert len(svc.store.outbox(code))==2
    assert "has not been completed" in svc.store.outbox(code)[-1]["body"]

def test_customer_cancel(svc):
    code=start(svc,DAMAGE)
    final=svc.resume(code,{"choice":"cancel"})
    assert final["values"]["outcome"]=="cancelled"
    assert not svc.store.refunds(code)

def test_late_refund_ineligible_never_interrupts(svc):
    code=start(svc,"My Bluetooth speaker arrived damaged. I want a refund.","1002")
    snap=svc.snapshot(code)
    assert snap["values"]["policy"]["age_days"]==10
    assert snap["values"]["outcome"]=="ineligible"
    assert not snap["pending"]
    assert not svc.store.refunds(code)
    [email]=svc.store.outbox(code)
    assert "7 days" in email["body"]
    with pytest.raises(ValueError): svc.resume(code,{"decision":"approve"})

def test_wrong_item_replacement(svc):
    code=start(svc,"I received the wrong product. Please send a replacement.","1003")
    assert svc.snapshot(code)["values"]["outcome"]=="replacement_requested"
    assert not svc.store.refunds(code)

def test_changed_mind_policy_unused(svc):
    code=start(svc,"I changed my mind. Please return my payment.","1004")
    assert svc.snapshot(code)["pending"][0]["kind"]=="human_approval"
    used=start(svc,"I no longer need it. I want my money back.","1006")
    assert svc.snapshot(used)["values"]["outcome"]=="ineligible"
    assert not svc.store.refunds(used)

def test_defect_warranty_repair(svc):
    code=start(svc,"My computer mouse stopped working. Can you fix it?","1005")
    assert svc.snapshot(code)["values"]["outcome"]=="repair_requested"
    assert not svc.store.refunds(code)

def test_unknown_order_and_unknown_reason(svc):
    code=start(svc,REFUND,"9999")
    assert svc.snapshot(code)["values"]["outcome"]=="information_required"
    assert "valid order" in svc.store.outbox(code)[0]["body"].lower()
    unknown=start(svc,"Hello, I have a question.")
    assert svc.snapshot(unknown)["values"]["outcome"]=="information_required"

def test_order_id_extracted_from_complaint(svc):
    code=start(svc,"Order #1001 arrived damaged. I want a refund.","")
    assert svc.snapshot(code)["values"]["order"]["order_id"]=="1001"

def test_policy_date_boundaries(svc):
    o=svc.store.order("1001")
    assert evaluate(o,"damaged","2026-12-27")["refund_eligible"] # day seven
    assert not evaluate(o,"damaged","2026-12-28")["refund_eligible"]
    assert evaluate(o,"damaged","2026-12-19")["age_days"]==-1
    code=start(svc,REFUND,"1001",complaint_date="2026-12-19")
    assert svc.snapshot(code)["values"]["outcome"]=="information_required"

def test_policy_configuration(svc):
    o=svc.store.order("1001"); rules=load_policy(); rules["damaged_days"]=3
    assert not evaluate(o,"damaged",DEMO_DATE,rules)["refund_eligible"]

def test_negative_and_ambiguous_refund_intent(svc):
    for msg in ("My headphones arrived damaged. I do not want a refund.", "My headphones arrived damaged. Refund or replacement?"):
        code=start(svc,msg)
        assert svc.snapshot(code)["pending"][0]["kind"]=="customer_choice"
        assert not svc.store.refunds(code)

def test_restart_and_case_isolation(svc):
    one=start(svc); two=start(svc,DAMAGE)
    reopened=SupportService(svc.directory,ModelClient())
    assert reopened.snapshot(one)["pending"][0]["kind"]=="human_approval"
    assert reopened.snapshot(two)["pending"][0]["kind"]=="customer_choice"
    reopened.resume(one,{"decision":"approve"})
    assert not reopened.store.refunds(two)
    assert reopened.snapshot(two)["pending"]

def test_restart_across_separate_cli_processes(tmp_path):
    def call(*args):
        return json.loads(subprocess.check_output([sys.executable,str(BASE/"cli.py"),"--data-dir",str(tmp_path),*args],cwd=BASE,text=True))
    first=call("start","--order","1001","--complaint",REFUND)
    code=first["case_code"]
    assert call("status",code)["pending"]
    assert call("refunds",code)==[]
    end=call("approve",code)
    assert end["values"]["outcome"]=="refunded"
    assert len(call("refunds",code))==len(call("outbox",code))==1

def test_no_duplicate_resume_and_tool_idempotency(svc):
    code=start(svc); svc.resume(code,{"decision":"approve"})
    with pytest.raises(ValueError): svc.resume(code,{"decision":"approve"})
    receipt=svc.store.refund(code,"1001",5000,True,True)
    assert receipt==svc.store.refunds(code)[0]["receipt"]
    assert len(svc.store.refunds(code))==1
    with pytest.raises(PermissionError): svc.store.refund("other","1001",5000,False,True)
    with pytest.raises(PermissionError): svc.store.refund("other","1001",5000,True,False)
    with pytest.raises(ValueError): svc.store.refund("other","1001",123,True,True)
    with pytest.raises(ValueError): svc.store.refund(code,"1002",8500,True,True)
    before=svc.store.outbox(code)[0]
    persisted=svc.store.email(code,"final","fake@example.com","different","different")
    assert persisted==before

def test_invalid_inputs_and_decisions(svc):
    with pytest.raises(ValueError): start(svc,"")
    with pytest.raises(ValueError): start(svc,order="abc")
    with pytest.raises(ValueError): svc.snapshot("not-a-code")
    code=start(svc,DAMAGE)
    with pytest.raises(ValueError): svc.resume(code,{"choice":"unavailable"})
    assert svc.snapshot(code)["pending"]

class FakeLLM(ModelClient):
    def __init__(self): super().__init__("mock","mock-model")
    def complete(self,engine,model,system,user):
        if "Classify" in system:
            return json.dumps({"complaint_type":"damaged","remedy":"refund","evidence":"undo the purchase"})
        if "workflow supervisor" in system:
            return "refund_tool" # intentionally unsafe proposal
        return "Thank you for bringing this issue to our attention."

def test_semantic_llm_and_bad_route_constrained(tmp_path):
    svc=SupportService(tmp_path,FakeLLM())
    code=start(svc,"The item broke in transit; please undo the purchase.",engine="groq")
    snap=svc.snapshot(code)
    assert snap["values"]["intent"]["remedy"]=="refund"
    assert snap["pending"][0]["kind"]=="human_approval"
    assert not svc.store.refunds(code)
    assert any("constrained" in e["detail"] for e in snap["values"]["events"])
    svc.resume(code,{"decision":"reject","reason":"Manual decision"})
    assert not svc.store.refunds(code)
    assert "Thank you for bringing" in svc.store.outbox(code)[0]["body"]

class DownLLM(FakeLLM):
    def complete(self,*args): raise RuntimeError("unavailable")

def test_model_outage_explicit_fallback(tmp_path):
    svc=SupportService(tmp_path,DownLLM())
    code=start(svc,engine="groq")
    state=svc.snapshot(code)["values"]
    assert state["requested_engine"]=="groq" and state["active_engine"]=="demo"
    assert state["engine_warning"]

def test_optional_route_outage_preserves_live_classification_and_approval(tmp_path):
    import httpx
    class RouteDown(FakeLLM):
        def __init__(self):
            super().__init__()
            self.calls=[]
        def complete(self,engine,model,system,user):
            if "workflow supervisor" in system:
                self.calls.append("route")
                req=httpx.Request("POST","https://api.example.test")
                raise httpx.HTTPStatusError("private details",request=req,response=httpx.Response(429,request=req))
            self.calls.append("classification" if "Classify" in system else "email")
            return super().complete(engine,model,system,user)
    client=RouteDown()
    svc=SupportService(tmp_path,client)
    code=start(svc,"The item broke in transit; please undo the purchase.",engine="groq")
    snap=svc.snapshot(code)
    assert snap["values"]["active_engine"]=="groq"
    assert "HTTP 429" in snap["values"]["engine_warning"]
    assert "private details" not in snap["values"]["engine_warning"]
    assert client.calls==["classification","route"]
    assert snap["pending"][0]["kind"]=="human_approval"
    assert not svc.store.refunds(code)
    end=svc.resume(code,{"decision":"approve"})
    assert end["values"]["active_engine"]=="groq"
    assert end["values"]["outcome"]=="refunded"
    assert client.calls==["classification","route","email"]
    assert "Thank you for bringing" in svc.store.outbox(code)[0]["body"]
    assert len(svc.store.refunds(code))==1

def test_email_outage_preserves_live_classification(tmp_path):
    class EmailDown(FakeLLM):
        def complete(self,engine,model,system,user):
            if "acknowledgement" in system:
                raise RuntimeError("private detail")
            return super().complete(engine,model,system,user)
    svc=SupportService(tmp_path,EmailDown())
    code=start(svc,"The item broke in transit; please undo the purchase.",engine="groq")
    end=svc.resume(code,{"decision":"reject","reason":"Manual decision"})
    assert end["values"]["active_engine"]=="groq"
    assert "verified template used" in end["values"]["engine_warning"]
    assert "private detail" not in end["values"]["engine_warning"]
    assert not svc.store.refunds(code)
    assert "No refund was processed" in svc.store.outbox(code)[0]["body"]

def test_gpt_oss_reasoning_budget(monkeypatch):
    import httpx
    real_client=httpx.Client
    def handler(request):
        body=json.loads(request.content)
        assert body["reasoning_effort"]=="low"
        assert body["max_completion_tokens"]>=2048
        return httpx.Response(200,json={"choices":[{"message":{"content":"human_approval"}}]})
    monkeypatch.setattr(httpx,"Client",lambda *a,**kw:real_client(*a,transport=httpx.MockTransport(handler),**kw))
    assert ModelClient("fake-key").complete("groq","openai/gpt-oss-20b","system","message")=="human_approval"

def test_ui_approval(tmp_path,monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("SUPPORT_DATA_DIR",str(tmp_path))
    # Force deterministic mode even if host has a cloud secret.
    monkeypatch.setenv("GROQ_API_KEY",""); monkeypatch.setenv("OLLAMA_MODEL","")
    app=AppTest.from_file(str(BASE/"app.py"),default_timeout=30).run()
    assert not app.exception
    next(b for b in app.button if b.label=="Start AI workflow").click().run()
    assert not app.exception
    assert any("refund tool has not executed" in w.value for w in app.warning)
    next(b for b in app.button if b.label=="Approve simulated refund").click().run()
    assert not app.exception
    assert any("Simulated refund recorded" in w.value for w in app.success)

def test_visual_graph_matches_compiled_workflow(svc):
    from support_app.graph_view import graph_dot
    with svc.graph() as compiled:
        graph=compiled.get_graph()
        dot=graph_dot(graph)
    for node_id in graph.nodes:
        assert f'{json.dumps(node_id)} [label=' in dot
    for edge in graph.edges:
        style="dashed" if edge.conditional else "solid"
        assert f'{json.dumps(edge.source)} -> {json.dumps(edge.target)} [style={style}' in dot
    assert dot.count(" -> ")==len(graph.edges)

def test_ui_system_architecture_graph(tmp_path,monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("SUPPORT_DATA_DIR",str(tmp_path))
    monkeypatch.setenv("GROQ_API_KEY","")
    monkeypatch.setenv("OLLAMA_MODEL","")
    app=AppTest.from_file(str(BASE/"app.py"),default_timeout=30)
    app.session_state["page_nav"]="System info"
    app.run()
    assert not app.exception
    charts=app.get("graphviz_chart")
    assert len(charts)==1
    assert "Human Approval" in charts[0].proto.spec
    assert "Refund Tool" in charts[0].proto.spec
    assert any("How the supervisor chooses" in h.value for h in app.subheader)

def saved_trace(svc,code):
    from support_app.graph_view import checkpoint_trace,graph_dot
    with svc.graph() as compiled:
        trace=checkpoint_trace(compiled.get_state_history(svc.config(code)))
        return trace,graph_dot(compiled.get_graph(),trace)

@pytest.mark.parametrize("decision",["approve","reject"])
def test_case_trace_refund_before_and_after_approval(svc,decision):
    code=start(svc)
    trace,dot=saved_trace(svc,code)
    assert [d["route"] for d in trace["decisions"]]==["order_agent","policy_agent","resolution_agent","human_approval"]
    assert trace["decisions"][-1]["status"]=="Awaiting decision"
    assert trace["interrupted"]==["human_approval"]
    assert "Human Approval\\nAwaiting decision" in dot
    assert "Refund Tool\\nNot reached" in dot
    assert not svc.store.refunds(code)
    # Reopen the same case using the persisted checkpoints.
    reopened=SupportService(svc.directory,ModelClient())
    assert saved_trace(reopened,code)[0]==trace
    reopened.resume(code,{"decision":decision,"reason":"Missing evidence" if decision=="reject" else ""})
    end,dot=saved_trace(reopened,code)
    routes=[d["route"] for d in end["decisions"]]
    expected=["order_agent","policy_agent","resolution_agent","human_approval"]
    if decision=="approve":
        expected+=["refund_tool"]
        assert "Refund Tool\\nCompleted" in dot
    else:
        assert "Refund Tool\\nSkipped" in dot
    assert routes==expected+["communication_agent","finish"]
    assert end["complete"] and all(d["status"]=="Completed" for d in end["decisions"])

def test_case_trace_repeated_agents_and_customer_interrupt(svc):
    code=start(svc,DAMAGE)
    trace,dot=saved_trace(svc,code)
    assert trace["interrupted"]==["customer_choice"]
    assert "Customer Choice\\nAwaiting decision" in dot
    svc.resume(code,{"choice":"replacement"})
    completed,dot=saved_trace(svc,code)
    routes=[d["route"] for d in completed["decisions"]]
    assert routes==["order_agent","policy_agent","resolution_agent","communication_agent","customer_choice","resolution_agent","communication_agent","finish"]
    assert completed["complete"]
    assert "Resolution Agent\\nCompleted (2 visits)" in dot
    assert "Communication Agent\\nCompleted (2 visits)" in dot
    assert not svc.store.refunds(code)

def test_case_trace_unknown_order_skips_approval(svc):
    code=start(svc,REFUND,order="9999")
    trace,dot=saved_trace(svc,code)
    assert trace["complete"]
    assert "Human Approval\\nSkipped" in dot
    assert "Refund Tool\\nSkipped" in dot
    assert all(d["route"] not in ("human_approval","refund_tool") for d in trace["decisions"])

def test_ui_case_workflow_tab(tmp_path,monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("SUPPORT_DATA_DIR",str(tmp_path))
    monkeypatch.setenv("GROQ_API_KEY","")
    monkeypatch.setenv("OLLAMA_MODEL","")
    app=AppTest.from_file(str(BASE/"app.py"),default_timeout=30).run()
    next(b for b in app.button if b.label=="Start AI workflow").click().run()
    assert not app.exception
    assert any(t.label=="Workflow" for t in app.tabs)
    assert "Human Approval\\nAwaiting decision" in app.get("graphviz_chart")[0].proto.spec
    next(b for b in app.button if b.label=="Approve simulated refund").click().run()
    assert not app.exception
    assert "Refund Tool\\nCompleted" in app.get("graphviz_chart")[0].proto.spec

def test_ui_reject_and_reopen(tmp_path,monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("SUPPORT_DATA_DIR",str(tmp_path))
    monkeypatch.setenv("GROQ_API_KEY",""); monkeypatch.setenv("OLLAMA_MODEL","")
    svc=SupportService(tmp_path,ModelClient()); code=start(svc)
    app=AppTest.from_file(str(BASE/"app.py"),default_timeout=30).run()
    next(x for x in app.text_input if x.label=="Case code").set_value(code).run()
    next(b for b in app.button if b.label=="Open saved case").click().run()
    assert not app.exception
    next(x for x in app.text_input if x.label.startswith("Rejection reason")).set_value("Missing damage report").run()
    next(b for b in app.button if b.label=="Reject refund").click().run()
    assert not app.exception
    assert svc.snapshot(code)["values"]["outcome"]=="rejected"
    assert not svc.store.refunds(code)

def test_ui_customer_choice(tmp_path,monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("SUPPORT_DATA_DIR",str(tmp_path))
    monkeypatch.setenv("GROQ_API_KEY",""); monkeypatch.setenv("OLLAMA_MODEL","")
    svc=SupportService(tmp_path,ModelClient()); code=start(svc,DAMAGE)
    app=AppTest.from_file(str(BASE/"app.py"),default_timeout=30).run()
    next(x for x in app.text_input if x.label=="Case code").set_value(code).run()
    next(b for b in app.button if b.label=="Open saved case").click().run()
    assert not app.exception
    next(r for r in app.radio if r.label=="Simulate customer response").set_value("refund").run()
    next(b for b in app.button if b.label=="Submit customer choice").click().run()
    assert not app.exception
    assert svc.snapshot(code)["pending"][0]["kind"]=="human_approval"
    assert not svc.store.refunds(code)

@pytest.mark.parametrize("engine",["groq","ollama"])
def test_model_transport_protocol(monkeypatch,engine):
    """Verify HTTP request/response integration without actual credentials or inference."""
    import httpx
    real_client=httpx.Client
    def handler(request):
        body=json.loads(request.content)
        assert body["model"]=="test-model"
        assert body["messages"][0]["role"]=="system"
        assert body["messages"][1]["content"]=="customer message"
        if engine=="groq":
            assert request.url.path=="/openai/v1/chat/completions"
            assert request.headers["Authorization"]=="Bearer fake-test-key"
            return httpx.Response(200,json={"choices":[{"message":{"content":"Mock Groq output"}}]})
        assert request.url.path=="/api/chat"
        assert body["stream"] is False
        return httpx.Response(200,json={"message":{"content":"Mock Ollama output"}})
    def fake_client(*args,**kwargs):
        return real_client(*args,transport=httpx.MockTransport(handler),**kwargs)
    monkeypatch.setattr(httpx,"Client",fake_client)
    client=ModelClient("fake-test-key","test-model","test-model")
    expected="Mock Groq output" if engine=="groq" else "Mock Ollama output"
    assert client.complete(engine,"test-model","system prompt","customer message")==expected

def test_screenshot_iphone_order_mismatch(svc):
    code=start(svc,"i purchesed i phone i want my money back","1001")
    snap=svc.snapshot(code)
    assert snap["values"]["validation"]["status"]=="product_mismatch"
    assert snap["values"]["outcome"]=="information_required"
    assert not snap["pending"] and not svc.store.refunds(code)
    assert "originally ordered product" in svc.store.outbox(code)[0]["body"]

def test_mismatched_product_even_when_damaged_and_eligible(svc):
    code=start(svc,"My iPhone arrived damaged. I want my money back.","1001")
    snap=svc.snapshot(code)
    assert snap["values"]["validation"]["status"]=="product_mismatch"
    assert not snap["pending"] and not svc.store.refunds(code)

def test_order_reference_conflict(svc):
    code=start(svc,"Order #1002 arrived damaged. I want refund.","1001")
    snap=svc.snapshot(code)
    assert snap["values"]["validation"]["status"]=="order_conflict"
    assert not snap["pending"] and not svc.store.refunds(code)

def test_explicit_product_field(svc):
    code=start(svc,REFUND,claimed_product="Laptop")
    assert svc.snapshot(code)["values"]["validation"]["status"]=="product_mismatch"
    assert not svc.snapshot(code)["pending"]
    good=start(svc,REFUND,claimed_product="Wireless headset")
    assert svc.snapshot(good)["pending"][0]["kind"]=="human_approval"

def test_wrong_item_ordered_product_distinction(svc):
    code=start(svc,"I ordered headphones but received an iPhone. I want a replacement.")
    snap=svc.snapshot(code)
    assert snap["values"]["validation"]["status"]=="matched"
    assert snap["values"]["outcome"]=="replacement_requested"

def test_roman_urdu_and_spelling_examples(svc):
    for msg in ("Mere headphones toot gaye hain. Mujhe paise wapis chahiye.",
                "My headphones arrived damged. I want my refnd."):
        code=start(svc,msg)
        assert svc.snapshot(code)["pending"][0]["kind"]=="human_approval"
        assert not svc.store.refunds(code)

def test_ui_product_mismatch(tmp_path,monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("SUPPORT_DATA_DIR",str(tmp_path))
    monkeypatch.setenv("GROQ_API_KEY",""); monkeypatch.setenv("OLLAMA_MODEL","")
    app=AppTest.from_file(str(BASE/"app.py"),default_timeout=30).run()
    next(x for x in app.text_area if x.label=="Customer email / complaint").set_value("i purchesed i phone i want my money back")
    next(b for b in app.button if b.label=="Start AI workflow").click().run()
    assert not app.exception
    assert any("Product mismatch" in w.value for w in app.warning)
    assert not any(b.label=="Approve simulated refund" for b in app.button)
