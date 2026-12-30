import experiment as e,joint as j,strategy as m
from pathlib import Path
import pandas as pd
from math import dist
s=m.initial()
m.auto(s)
print('fixed C4', [i for i,b in m.fixed_station.items() if b==4])
for u in [[],[10],[10,19]]:
 print('relay',u,sorted(m.wireless(frozenset(u))))
print('T19-S34',dist(m.t[19],m.p[m.nw.SWITCH[34]]))
rows=[]
for plan in j.candidates(s,e.decide,e.ORDER,e.name,None):
  if not all(k in plan and e.name(plan[k])==a for k,a in zip(m.TEAMS,['E16','E27','R16-18'])):continue
  x=m.copy_state(s)
  first=e.name(plan['C'])
  jobs=plan
  while not j.full(x) and x['now']<1440:
    for k,t in jobs.items():rows.append([first,x['now'],k,e.name(t),t[3],t[4]])
    x=j.step(x,jobs)
    jobs=j.reference(x,e.decide)
  print(first,x['J'],x['now'])
pd.DataFrame(rows,columns=['first','minute','team','task','travel','work']).to_csv('runs/forecast_jobs.csv',index=False)
