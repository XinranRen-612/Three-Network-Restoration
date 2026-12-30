from pathlib import Path
import experiment as e, joint as j, strategy as m
import pandas as pd
from ast import literal_eval
old=j.candidates
def restrict(s,*args):
    for plan in old(s,*args):
        tasks={k:e.name(v) for k,v in plan.items()}
        if s['now']==0:
            if first and tasks.get('C')!=first:continue
            if fixed and any(tasks.get(k)!=a for k,a in zip(['E1','E2','R'],['E16','E27','R16-18'])):continue
        if complete and s['now']==15 and tasks.get('C')!='+19':continue
        yield plan
j.candidates=restrict
rows=[]
for case,first,fixed,complete in [('original',None,False,False),('swap','+10',True,False),('only10','+10',False,False),('chain','+10',False,True),('swap_chain','+10',True,True),('C4','C4',False,False)]:
    e.OUT=Path('runs')/case
    e.OUT.mkdir(parents=True,exist_ok=True)
    r=e.run('S4')
    r['case']=case
    rows.append(r)
    print(case,r,flush=True)
    y=pd.read_csv(e.OUT/'S4_jobs.csv')
    print(y[y.start<51].to_string(index=False))
    x=pd.read_csv(e.OUT/'S4_states.csv')
    for t in x.itertuples():
        live,v=m.grid(frozenset(literal_eval(t.closed)))
        assert abs(m.kw(live)/m.W-t.Q)<1e-8
        assert t.peak_ka<=.25 and t.source_mva<=5
    if complete:assert {10,19}==set(literal_eval(x[x.start==50].iloc[0].powered))
pd.DataFrame(rows).to_csv('runs/summary.csv',index=False)
