"""Rebuild every exported event state, route, control link and objective."""
import ast
import pandas as pd
import networkx as nx
from math import dist
import network as n
import disaster as d
import strategy as m
from network import OUT

def near(a,b):
    assert abs(a-b)<1e-6,(a,b)

def verify(root,r,minutes=90,budget=4):
    code=r.policy
    x=pd.read_csv(root/f'{code}_states.csv')
    y=pd.read_csv(root/f'{code}_jobs.csv')
    assert x.start.iloc[0]==0 and x.end.iloc[-1]==d.T
    assert list(x.start[1:])==list(x.end[:-1]) and (x.end>x.start).all()
    assert (y.groupby('team').end.shift().fillna(0)<=y.start).all()
    assert (y.start<=y.arrival).all() and (y.arrival<y.end).all()
    for k,group in y.groupby('team'):
        pos=d.BASE[k]
        for j in group.itertuples():
            completed=set(y.task[y.end<=j.start])
            g=m.roads.copy()
            for u,v in list(g.edges):
                e=(u,v) if (u,v) in d.ROAD else (v,u)
                f=1 if e not in d.ROAD or 'R%d-%d'%e in completed else d.ROAD[e][0]
                if not f:g.remove_edge(u,v)
                else:g[u][v]['time']=int(g[u][v]['free_flow_time']*d.MIN_PER_UNIT*f)
            a=nx.single_source_dijkstra_path_length(g,pos,weight='time')
            if j.task.startswith('wait'):
                assert j.entry not in a
                continue
            assert a[j.entry]==j.arrival-j.start
            pos=j.entry
            kind=j.task[0]
            if kind=='R':
                edge=tuple(map(int,j.task[1:].split('-')))
                assert pos in edge
                pos=next(u for u in edge if u!=pos)
                duration=d.ROAD[edge][1]
            else:
                i=int(j.task[1:])
                if kind=='E':duration=d.REPAIR[i]
                elif kind=='C':duration=minutes if i==4 else d.BROKEN[i]
                else:duration={'S':d.MANUAL,'+':d.INSTALL,'-':d.REMOVE}[kind]
            assert j.end-j.arrival==duration
    previous=set(range(1,33))-set(d.REPAIR)
    J=ens=0
    bat={b:d.BATTERY for b in m.station_bus}
    changes=[]
    for row in x.itertuples():
        dt=row.end-row.start
        c=set(ast.literal_eval(row.closed))
        done=set(y.task[y.end<=row.start])
        assert all('E'+str(i) in done for i in c & set(d.REPAIR))
        live,v=m.grid(c)
        src=m.net.res_ext_grid.iloc[0]
        near(v,row.vmin)
        near(m.net.res_line.i_ka.max(),row.peak_ka)
        near(abs(complex(src.p_mw,src.q_mvar)),row.source_mva)
        assert row.peak_ka<=m.LIMIT_KA and row.source_mva<=m.LIMIT_MVA
        lost=set(m.load)-live
        assert set(ast.literal_eval(row.offline))==lost
        near(m.kw(live)/m.W,row.Q)
        near(sum(m.load[i] for i in lost),row.lost_kw)
        J+=m.kw(lost)*dt/60
        ens+=row.lost_kw*dt/60
        sites=set()
        powered=set()
        for job in y[y.task.str.startswith('+')].itertuples():
            u=int(job.task[1:])
            remove=y[y.task=='-'+str(u)].iloc[0]
            if job.end<=row.start<remove.arrival:
                sites.add(u)
                if row.start<job.end+d.LIFE:powered.add(u)
        assert len(sites)<=budget and set(ast.literal_eval(row.sites))==sites
        assert set(ast.literal_eval(row.powered))==powered
        online=set()
        for b,bus in m.station_bus.items():
            if b in d.BROKEN and 'C'+str(b) not in done:continue
            if bus in live or bat[b]>0:online.add(b)
            if bus not in live:bat[b]=max(0,bat[b]-dt)
        links={i for i,b in m.fixed_station.items() if b in online}
        reach={n.GATE}
        for _ in range(n.MAX_HOPS-1):
            reach=reach|{u for u in powered if any(dist(m.t[u],m.t[v])<=n.RADIUS for v in reach)}
        links|={i for i,b in n.SWITCH.items() if any(dist(m.t[u],m.p[b])<=n.RADIUS for u in reach)}
        assert links==set(ast.literal_eval(row.control)),(code,row.start,links,row.control)
        for i in c-previous:
            manual=any((y.task=='S'+str(i))&(y.end==row.start))
            if not manual:
                assert row.start>=d.REMOTE
                prior=x[(x.end>row.start-d.REMOTE)&(x.start<row.start)]
                assert all(i in ast.literal_eval(z) for z in prior.control)
            changes.append([row.start,i,'field' if manual else 'remote',row.Q])
        previous=c
    near(J,r.J);near(ens,r.ENS);near(1-J/(24*m.W),r.R)
    assert x.end[x.Q<1].max()==r.T100 and x.end[x.Q<.9].max()==r.T90
    pd.DataFrame(changes,columns=['minute','closed_line','mode','Q']).to_csv(root/f'{code}_closures.csv',index=False)
    if code=='S4':
        z=pd.read_csv(root/'S4_scores.csv')
        assert ((z.J_ref-z.J_trial-z.I*z.duration/60).abs()<1e-6).all()
    print(root.name,code,len(x),'intervals PASS')
    return len(x)

if __name__=='__main__':
    a=pd.read_csv(OUT/'summary.csv')
    b=pd.read_csv(OUT/'sensitivity.csv')
    assert set(a.policy)=={'S1','S2','S3','S4','Base'} and len(a)==5
    assert len(b)==12 and len(b.drop_duplicates(['minutes','budget']))==12
    count=sum(verify(OUT,r) for r in a.itertuples())
    for r in b.itertuples():
        root=OUT/f't{r.minutes}_b{r.budget}'
        count+=verify(root,r,r.minutes,r.budget)
        if r.minutes==90 and r.budget==4:
            for tag in ['jobs','states','scores']:
                f='S4_'+tag+'.csv'
                assert (root/f).read_bytes()==(OUT/f).read_bytes()
    print(count,'intervals checked; repeated baseline identical')
