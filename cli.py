"""CLI for proving restart/resume across separate processes."""
import argparse
import json
from support_app.service import SupportService,DEMO_DATE

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--data-dir")
    subs=parser.add_subparsers(dest="cmd",required=True)
    start=subs.add_parser("start")
    start.add_argument("--complaint",required=True); start.add_argument("--order",default="")
    start.add_argument("--date",default=DEMO_DATE); start.add_argument("--engine",default="demo")
    for name in ("status","approve","reject","choose","outbox","refunds","retry"):
        sub=subs.add_parser(name); sub.add_argument("code")
        if name=="reject": sub.add_argument("--reason",required=True)
        if name=="choose": sub.add_argument("choice")
    subs.add_parser("graph")
    a=parser.parse_args()
    svc=SupportService(a.data_dir)
    if a.cmd=="start":
        code=svc.start(a.complaint,a.order,a.date,a.engine)
        result={"case_code":code,**svc.snapshot(code)}
    elif a.cmd=="status": result=svc.snapshot(a.code)
    elif a.cmd=="choose": result=svc.resume(a.code,{"choice":a.choice})
    elif a.cmd in ("approve","reject"): result=svc.resume(a.code,{"decision":a.cmd,"reason":getattr(a,"reason","")})
    elif a.cmd=="outbox": result=svc.store.outbox(a.code)
    elif a.cmd=="refunds": result=svc.store.refunds(a.code)
    elif a.cmd=="retry": result=svc.retry(a.code)
    else:
        print(svc.mermaid());return
    print(json.dumps(result,indent=2,ensure_ascii=False))

if __name__=="__main__": main()
