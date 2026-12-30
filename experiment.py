"""单一固定灾情。两个布尔值仅表示是否交换交通、通信信息。"""
import pandas as pd
import strategy as m
import joint
import disaster as d
from network import OUT

POLICY={'S1':(False,False),'S2':(True,False),'S3':(False,True),'S4':(True,True)}
ORDER={'E1':[6,13,16],'E2':[27,23],'C':[3,4,5]}
def name(j):
    a,i=j[:2]
    return 'R%d-%d'%m.ROADS[i] if a=='R' else a+str(i)

def decide(s,k,road,comm,done):
    # 先选任务再检查能否到达。无交通信息时不允许跳过队首。
    jobs=m.options(s,k)
    if k=='R':
        def key(j):
            u,v=m.ROADS[j[1]]
            requested=road and (6 in s['faults'] or (comm and 3 in s['broken']))
            opens=requested and 14 in (u,v) and j[5]>0
            return (not opens, j[3]+j[4] if opens else 0,
                    d.ROAD[u,v][0],-m.roads[u][v]['capacity'])
        return sorted(jobs,key=key),None
    if done:
        if k=='C' and s['placed']:
            u=min(s['placed'])
            dist=m.travel(frozenset(s['roads']))[s['pos'][k]]
            if u in dist:
                return [('-',u,u,dist[u],d.REMOVE,0)],None
        return [],None
    if k=='C' and comm:
        # 固定算例的备用通道 G—10—19—S35。只在有实际遥控需求时建链。
        if 35 in m.operations(s) and 35 not in m.links(s):
            for u in (10,19):
                if u not in s['placed']:
                    return [j for j in jobs if j[:2]==('+',u)],None
    kind='C' if k=='C' else 'E'
    pending=s['broken'] if k=='C' else s['faults']
    ids=[i for i in ORDER[k] if i in pending]
    queue=[j for i in ids for j in jobs if j[:2]==(kind,i)]
    switches=sorted([j for j in jobs if j[0]=='S'],key=lambda j:(-j[5],j[3]))
    if ids and (not queue or queue[0][1]!=ids[0]) and not (road and (k!="C" or comm)):
        return [],kind+str(ids[0])
    if k=='C':
        return queue,None
    # 交通可协调时，受阻的首项让位于可立即转供的开关或后续故障。
    if ids and (not queue or queue[0][1]!=ids[0]):
        if comm and 35 in m.operations(s):
            switches=[j for j in switches if j[1] not in (33,35)]
        return switches+queue,None
    return queue+switches,None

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
            logs.append([k,'wait:'+task,t,t,s['now'],14])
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
    return dict(policy=code,Q0=x.Q.iloc[0],J=s['J'],R=1-s['J']/(24*m.W),
                T90=x.end[x.Q<.9].max(),T100=x.end[x.Q<1].max(),
                wait_E=(wait.end-wait.start)[wait.team!='C'].sum(),
                wait_C=(wait.end-wait.start)[wait.team=='C'].sum())

if __name__=='__main__':
    result=pd.DataFrame([run(i) for i in POLICY])
    assert result.Q0.nunique()==1
    result.to_csv(OUT/'summary.csv',index=False)
    print(result.round(4))
