"""任务分区只定义在算例数据中。参考规则不识别具体故障编号。"""
from functools import lru_cache
from math import dist
import networkx as nx
import strategy as m
import network as n
import disaster as d

@lru_cache(None)
def paths(target):
    graph=n.mesh(m.t,n.SITES)
    for i in list(graph):
        if dist(m.t[i],m.p[n.SWITCH[target]])<=n.RADIUS:
            graph.add_edge(i,'end')
    if 'end' not in graph:
        return ()
    return tuple(tuple(p[1:-1]) for p in nx.all_simple_paths(graph,n.GATE,'end',cutoff=n.MAX_HOPS))

def relay(s,jobs):
    available={j[1]:j for j in jobs if j[0]=='+'}
    if not available:
        return None
    live={i for i,v in s['placed'].items() if s['life'][v]>0}
    choices=[]
    for op,gain in m.operations(s).items():
        target=abs(op)
        if target not in n.SWITCH or target in m.links(s):
            continue
        for path in paths(target):
            missing=[u for u in path if u not in live]
            if missing and len(missing)<=len(m.spare(s)) and set(missing)<=available.keys():
                j=available[missing[0]]
                choices.append((-gain,len(missing),j[3],path,j))
    return min(choices)[-1] if choices else None

def entry(task):
    return int((m.lines if task[0]=='E' else m.stations).at[int(task[1:]),'access'])

def decide(s,k,road,comm,done):
    jobs=m.options(s,k)
    if k=='R':
        targets={entry('E'+str(i)) for i in s['faults']}
        if comm:
            targets.update(entry('C'+str(i)) for i in s['broken'])
        access=m.travel(frozenset(s['roads']))[s['pos'][k]]
        def key(j):
            u,v=m.ROADS[j[1]]
            opens=road and bool(({u,v}&targets)-access.keys()) and j[5]>0
            return (not opens,j[3]+j[4] if opens else 0,d.ROAD[u,v][0],-m.roads[u][v]['capacity'])
        return sorted(jobs,key=key),None
    if done:
        if k=='C' and s['placed']:
            a=m.travel(frozenset(s['roads']))[s['pos'][k]]
            return [('-',u,u,a[u],d.REMOVE,0) for u in sorted(s['placed']) if u in a],None
        return [],None
    if k=='C' and comm:
        job=relay(s,jobs)
        if job:
            return [job],None
    kind='C' if k=='C' else 'E'
    pending=s['broken'] if k=='C' else s['faults']
    ids=[i for i in d.ORDER[k] if i in pending]
    queue=[j for i in ids for j in jobs if j[:2]==(kind,i)]
    switches=sorted([j for j in jobs if j[0]=='S'],key=lambda j:(-j[5],j[3],j[1]))
    blocked=ids and (not queue or queue[0][1]!=ids[0])
    if blocked and not (road and (k!='C' or comm)):
        return [],kind+str(ids[0])
    return (switches+queue if blocked else queue+switches),None
