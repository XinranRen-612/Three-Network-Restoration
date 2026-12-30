"""S4 专用。候选评分、联合派工与实际执行均调用同一个事件仿真器。"""
from itertools import product
import strategy as m
import disaster as d

WIDTH, DEPTH = 3, 2

def full(s):
    return m.kw(m.check(s['closed'])[0]) == m.W

def reference(s, rule, forced=None):
    """强制一项后按原联合预案补齐其余空闲队伍。"""
    x=m.copy_state(s)
    plan=dict(forced or {})
    m.assign(x,plan)
    for k in m.TEAMS:
        if k not in x['busy']:
            jobs,_=rule(x,k,True,True,False)
            if jobs:
                plan[k]=jobs[0]
                m.assign(x,{k:jobs[0]})
    return plan

def forecast(s,rule):
    """由当前分支续排到全复电或24小时，返回累计损失和复电时刻。"""
    x=m.copy_state(s)
    while x['now']<d.T and not full(x):
        m.assign(x,reference(x,rule))
        m.advance(x,d.T)
    return round(x['J'],7),x['now']

def step(s,plan):
    x=m.copy_state(s)
    m.assign(x,plan)
    m.advance(x,d.T)
    return x

def candidates(s,rule,orders,label,log):
    ref=reference(s,rule)
    base=forecast(step(s,ref),rule)[0]
    choices={}
    for k in m.TEAMS:
        if k in s['busy']:
            continue
        scores=[]
        for j in m.options(s,k):
            # 保留专业分区；中继仅在 S35 存在需求时按 10、19 顺序建设。
            if j[0]=='E' and j[1] not in orders[k]:
                continue
            if j[0] in ('+','-') and j!=ref.get(k):
                continue
            plan=reference(s,rule,{k:j})
            cost=forecast(step(s,plan),rule)[0]
            rate=(base-cost)*60/(j[3]+j[4])
            scores.append((rate,j))
            if log is not None:
                log.append([s['now'],k,label(j),j[3]+j[4],base,cost,rate])
        scores.sort(key=lambda pair:-pair[0])
        choices[k]=[j for _,j in scores[:2]]
        if k in ref and ref[k] not in choices[k]:
            choices[k].append(ref[k])
    # 联合组合及一队等到下个事件的分支。不可全员无事等待。
    yield ref
    for group in product(*[v or [None] for v in choices.values()]):
        plan={k:j for k,j in zip(choices,group) if j}
        if plan!=ref and len({j[:2] for j in plan.values()})==len(plan):
            yield plan
    for k in ref:
        if len(ref)>1 or s['busy'] or s['remote']:
            yield {q:j for q,j in ref.items() if q!=k}

def search(s,rule,orders,label,log):
    """保留累计损失最小的三条路径，损失相同时优先更早全部复电。"""
    nodes=[(s,None)]
    for depth in range(DEPTH):
        pool=[]
        for state,first in nodes:
            if state['now']>=d.T or full(state):
                pool.append((forecast(state,rule),state,first))
                continue
            for plan in candidates(state,rule,orders,label,log if depth==0 else None):
                x=step(state,plan)
                pool.append((forecast(x,rule),x,plan if first is None else first))
        pool.sort(key=lambda row:row[0])
        nodes=[(x,first) for _,x,first in pool[:WIDTH]]
    return nodes[0][1]
