"""Persistent case API: stable opaque case codes are the only public resume handles."""
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4
from datetime import date
import os
import re
import threading
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command
from .store import Store
from .llm import ModelClient
from .workflow import build_graph
from .validation import ORDER_REF

DEMO_DATE="2026-12-24"
DEFAULT_RUNTIME=Path(__file__).resolve().parents[1]/"runtime"
# Serializes start/resume/retry within one web server process.
_LOCK=threading.RLock()

class SupportService:
    def __init__(self, directory=None, client=None):
        self.directory=Path(directory or os.environ.get("SUPPORT_DATA_DIR") or DEFAULT_RUNTIME).resolve()
        self.directory.mkdir(parents=True,exist_ok=True)
        self.checkpoint_path=self.directory/"checkpoints.sqlite"
        self.store=Store(self.directory)
        self.client=client or ModelClient(os.environ.get("GROQ_API_KEY",""),os.environ.get("GROQ_MODEL","openai/gpt-oss-20b"),os.environ.get("OLLAMA_MODEL",""),os.environ.get("OLLAMA_URL","http://localhost:11434"))
    @contextmanager
    def graph(self):
        with SqliteSaver.from_conn_string(str(self.checkpoint_path)) as saver:
            yield build_graph(saver,self.store,self.client)
    @staticmethod
    def config(code):
        if not isinstance(code,str) or not re.fullmatch(r"[a-f0-9]{32}",code): raise ValueError("Invalid case code")
        return {"configurable":{"thread_id":code},"recursion_limit":48}
    def start(self, complaint, order_id="", complaint_date=DEMO_DATE, engine="demo", code=None, *, claimed_product=""):
        complaint=complaint.strip()
        claimed_product=claimed_product.strip()
        if len(claimed_product)>150: raise ValueError("Product name must not exceed 150 characters")
        order_id=order_id.strip().lstrip("#")
        if not 1<=len(complaint)<=2000: raise ValueError("Enter a complaint of 1–2000 characters")
        if order_id and not re.fullmatch(r"[0-9]{1,12}",order_id): raise ValueError("Order ID must contain digits only")
        if not order_id:
            refs=set(ORDER_REF.findall(complaint))
            if len(refs)==1: order_id=next(iter(refs))
        date.fromisoformat(complaint_date)
        if engine not in self.client.configured(): raise ValueError("Selected model engine is not configured")
        code=code or uuid4().hex
        config=self.config(code)
        with _LOCK,self.graph() as graph:
            if graph.get_state(config).values: raise ValueError("Case code already exists")
            graph.invoke({"thread_id":code,"complaint":complaint,"order_id":order_id,"complaint_date":complaint_date,"claimed_product":claimed_product,
                          "requested_engine":engine,"active_engine":engine,"model":self.client.model_for(engine),
                          "status":"running","steps":0,"events":[]},config)
        return code
    def snapshot(self,code):
        with self.graph() as graph:
            snap=graph.get_state(self.config(code))
            return {"values":dict(snap.values),"pending":[i.value for task in snap.tasks for i in task.interrupts],"next":list(snap.next)}
    def resume(self,code,response):
        config=self.config(code)
        with _LOCK,self.graph() as graph:
            snap=graph.get_state(config)
            pending=[i.value for task in snap.tasks for i in task.interrupts]
            if not snap.values or len(pending)!=1: raise ValueError("Case has no pending decision")
            p=pending[0]
            if p["kind"]=="customer_choice":
                if response.get("choice") not in p["options"]: raise ValueError("Choose a valid customer remedy")
                payload={"choice":response["choice"]}
            elif p["kind"]=="human_approval":
                choice=response.get("decision")
                if choice not in ("approve","reject"): raise ValueError("Approve or reject the refund")
                reason=response.get("reason","")
                if choice=="reject" and (not isinstance(reason,str) or not 1<=len(reason.strip())<=500):
                    raise ValueError("Enter a rejection reason (1–500 characters)")
                payload={"decision":choice,"reason":reason.strip() if isinstance(reason,str) else ""}
            else: raise ValueError("Unknown interrupt")
            graph.invoke(Command(resume=payload),config)
        return self.snapshot(code)
    def retry(self,code):
        with _LOCK,self.graph() as graph:
            config=self.config(code)
            snap=graph.get_state(config)
            if not snap.values or not snap.next or any(task.interrupts for task in snap.tasks):
                raise ValueError("No retryable work")
            graph.invoke(None,config)
        return self.snapshot(code)
    def mermaid(self):
        with self.graph() as graph: return graph.get_graph().draw_mermaid()
