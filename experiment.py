"""单一固定灾情。布尔值控制交通和通信协调规则，S4另用单步前瞻。"""
import pandas as pd
import strategy as m
import joint
import disaster as d
from network import OUT

POLICY={'S1':(False,False),'S2':(True,False),'S3':(False,True),'S4':(True,True)}
from policy import decide, entry
from disaster import ORDER
POLICY["Base"]=(True,True)
def name(j):
    a,i=j[:2]
    return 'R%d-%d'%m.ROADS[i] if a=='R' else a+str(i)

def run(code):
    road,comm=POLICY[code]
    s=m.initial()
    m.auto(s)
    trace,logs,ranks=[],[],[]
    scores=[]
    while s['now']<d.T:
        t=s['now']
        done=m.kw(m.check(s['closed'])[0])==m.W
        waiting={}
        optimize=code=='S4' and not done
        plan=joint.search(s,decide,ORDER,name,scores) if optimize else {}
        for k in m.TEAMS:
            if k in s['busy'] or (done and k!='C'):
                continue
            if optimize:
                jobs,block=([plan[k]] if k in plan else []),None
            else:
                jobs,block=decide(s,k,road,comm,done)
            if block:
                waiting[k]=block
            if not jobs:
                continue
            j=jobs[0]
            ranks.append([t,k,' > '.join(map(name,jobs))])
            logs.append([k,name(j),t,t+j[3],t+j[3]+j[4],j[2]])
            m.assign(s,{k:j})
        if s['remote']:
            ranks.append([t,'auto','S'+str(s['remote'][1])])
        m.advance(s,d.T,trace)
        for k,task in waiting.items():
            logs.append([k,'wait:'+task,t,t,s['now'],entry(task)])
    if scores:
        pd.DataFrame(scores,columns=['minute','team','task','duration','J_ref','J_trial','I']).to_csv(OUT/'S4_scores.csv',index=False)
    x=pd.DataFrame(trace)
    y=pd.DataFrame(logs,columns=['team','task','start','arrival','end','entry'])
    for suffix,table in [('states',x),('jobs',y),('priority',pd.DataFrame(ranks,columns=['minute','team','order']))]:
        table.to_csv(OUT/f'{code}_{suffix}.csv',index=False)
    dt=x.end-x.start
    assert dt.sum()==d.T and abs(((1-x.Q)*dt).sum()*m.W/60-s['J'])<1e-6
    assert x.Q.iloc[-1]==1 and not s['placed']
    assert (y.start>=y.groupby('team').end.shift().fillna(0)).all()
    wait=y[y.task.str.startswith('wait')]
    return dict(policy=code,Q0=x.Q.iloc[0],J=s['J'],ENS=s['ENS'],R=1-s['J']/(24*m.W),
                T90=x.end[x.Q<.9].max(),T100=x.end[x.Q<1].max(),
                wait_E=(wait.end-wait.start)[wait.team!='C'].sum(),
                wait_C=(wait.end-wait.start)[wait.team=='C'].sum())

if __name__=='__main__':
    result=pd.DataFrame([run(i) for i in POLICY])
    assert result.Q0.nunique()==1
    result.to_csv(OUT/'summary.csv',index=False)
    print(result.round(4))
