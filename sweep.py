"""逐个改变C4维修时间，保持道路和电力灾损一致。"""
import experiment as e
import network as n
import disaster as d
import pandas as pd

def sweep():
    out,old,stock=e.OUT,d.BROKEN[4],n.STOCK
    rows=[]
    try:
        for duration in [30,60,90,120,150,180]:
            for budget in [stock,0]:
                d.BROKEN[4],n.STOCK=duration,budget
                e.OUT=out/f't{duration}_b{budget}'
                e.OUT.mkdir(exist_ok=True)
                r=e.run('S4')
                jobs=pd.read_csv(e.OUT/'S4_jobs.csv')
                rows.append(dict(r,minutes=duration,budget=budget,first=jobs[jobs.team=='C'].task.iloc[0]))
    finally:
        e.OUT,d.BROKEN[4],n.STOCK=out,old,stock
    x=pd.DataFrame(rows)
    x.to_csv(out/'sensitivity.csv',index=False)
    print(x[['minutes','budget','first','J','T100']])
if __name__=='__main__':
    sweep()
