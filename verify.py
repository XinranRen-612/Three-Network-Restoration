"""从导出的开关集合重新运行交流潮流，独立积分并核对操作与任务记录。"""
from ast import literal_eval
import pandas as pd
import strategy as m
from network import OUT
import disaster as d

summary=pd.read_csv(OUT/'summary.csv').set_index('policy')
assert list(summary.index)==['S1','S2','S3','S4']
for code,r in summary.iterrows():
    x=pd.read_csv(OUT/f'{code}_states.csv')
    y=pd.read_csv(OUT/f'{code}_jobs.csv')
    assert x.start.iloc[0]==0 and x.end.iloc[-1]==1440
    assert list(x.start[1:])==list(x.end[:-1])
    assert (y.groupby('team').end.shift().fillna(0)<=y.start).all()
    assert (y.start<=y.arrival).all() and (y.arrival<=y.end).all()
    total=0
    previous=set(range(1,33))-set(d.REPAIR)
    events=[]
    for row in x.itertuples():
        closed=set(literal_eval(row.closed))
        if row.start==0:
            assert closed==previous
        repaired={int(j.task[1:]) for j in y.itertuples() if j.task.startswith('E') and j.end<=row.start}
        assert not (closed & (set(d.REPAIR)-repaired))
        live,v=m.grid(closed)
        source=m.net.res_ext_grid.iloc[0]
        assert m.net.res_line.i_ka.max()<=.25 and (source.p_mw**2+source.q_mvar**2)<=25
        assert abs(m.kw(live)/m.W-row.Q)<1e-8
        total+=(m.W-m.kw(live))*(row.end-row.start)/60
        for i in closed-previous:
            events.append([row.start,i,round(row.Q,6)])
        previous=closed
    assert abs(total-r.J)<1e-6 and abs(1-total/(24*m.W)-r.R)<1e-7
    assert x.end[x.Q<1].max()==r.T100
    pd.DataFrame(events,columns=['minute','closed_line','Q']).to_csv(OUT/f'{code}_closures.csv',index=False)
    print(code,'OK',len(x),'intervals')
z=pd.read_csv(OUT/'S4_scores.csv')
assert ((z.J_ref-z.J_trial-z.I*z.duration/60).abs()<1e-6).all()

# 图6至9的事件一致性校核。本算例各投放点仅用一次。
import experiment as ex
import joint
from itertools import pairwise
stages=[]
for code,r in summary.iterrows():
    x=pd.read_csv(OUT/f'{code}_states.csv')
    y=pd.read_csv(OUT/f'{code}_jobs.csv')
    c=pd.read_csv(OUT/f'{code}_closures.csv')
    assert x.end[x.Q<.90].max()==r.T90
    assert set(x.start[x.Q.diff().fillna(0)!=0])==set(c.minute)
    assert x.peak_ka.max()<=m.LIMIT_KA and x.source_mva.max()<=m.LIMIT_MVA and x.vmin.min()>=.9
    # 按出发时已修复路段复算实际行驶时长，清障队从另一端驶出。
    for k,group in y.groupby('team'):
        pos=d.BASE[k]
        for j in group.itertuples():
            completed=set(y.task[y.end<=j.start])
            remaining=frozenset(i for i,(a,b) in enumerate(m.ROADS) if f'R{a}-{b}' not in completed)
            access=m.travel(remaining)[pos]
            if j.task.startswith('wait'):
                assert j.entry not in access
                continue
            assert access[j.entry]==j.arrival-j.start
            pos=j.entry
            if k=='R':
                a,b=map(int,j.task[1:].split('-'))
                pos=b if pos==a else a
            if j.task.startswith('S'):
                assert (j.end,int(j.task[1:])) in set(zip(c.minute,c.closed_line))
    for row in x.itertuples():
        sites=set()
        powered=set()
        for j in y[y.task.str.startswith('+')].itertuples():
            u=int(j.task[1:])
            remove=y[y.task=='-'+str(u)].iloc[0]
            if j.end<=row.start<remove.arrival:
                sites.add(u)
                if row.start<j.end+d.LIFE:
                    powered.add(u)
        assert set(literal_eval(row.sites))==sites
        assert set(literal_eval(row.powered))==powered
        assert (35 in m.wireless(frozenset(powered)))==(code=='S3' and 50<=row.start<495)
    for a,b in pairwise([0,140,147,1440]):
        value=sum(max(0,min(b,t.end)-max(a,t.start))*(1-t.Q)*m.W/60 for t in x.itertuples())
        stages.append([code,a,b,value])
    assert abs(sum(item[3] for item in stages[-3:])-r.J)<1e-6
pd.DataFrame(stages,columns=['policy','start','end','J']).to_csv(OUT/'interval_J.csv',index=False)
# 与S4首轮搜索使用同一参照，复算首轮单项与组合的续排损失。
s=m.initial()
m.auto(s)
y=pd.read_csv(OUT/'S4_jobs.csv')
for k in m.TEAMS:
    for j in m.options(s,k):
        q=z[(z.minute==0)&(z.team==k)&(z.task==ex.name(j))]
        if not q.empty:
            trial=joint.reference(s,ex.decide,{k:j})
            assert abs(joint.forecast(joint.step(s,trial),ex.decide)[0]-q.iloc[0].J_trial)<1e-6
plans=[]
for plan in joint.candidates(s,ex.decide,ex.ORDER,ex.name,None):
    value,end=joint.forecast(joint.step(s,plan),ex.decide)
    plans.append([*(ex.name(plan[k]) if k in plan else 'hold' for k in m.TEAMS),value,end])
pd.DataFrame(plans,columns=[*m.TEAMS,'J','T100']).to_csv(OUT/'first_plans.csv',index=False)
for r in y[y.start<summary.loc['S4','T100']].itertuples():
    assert ((z.minute==r.start)&(z.team==r.team)&(z.task==r.task)).any()
print('Figures 6-9 OK')
