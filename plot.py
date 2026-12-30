"""Render the four manuscript figures directly from verified tables."""
from pathlib import Path
import pandas as pd
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from network import OUT
import disaster as d
import numpy as np
dest=Path(__file__).resolve().parent/'figures'
dest.mkdir(exist_ok=True)
mpl.rcParams.update({'font.size':8,'axes.spines.right':False,'axes.spines.top':False,'pdf.fonttype':42,'axes.labelcolor':'#1c3446','text.color':'#1c3446','axes.edgecolor':'#8196a4','xtick.color':'#385364','ytick.color':'#385364'})
ink,red,green,blue,gold='#223b56','#b33936','#007869','#395eae','#ad6206'
def get(f):
    return pd.read_csv(OUT/(f+'.csv'))
def finish(f,name):
    for ext in ['pdf','png']:
        f.savefig(dest/(name+'.'+ext),dpi=420,bbox_inches='tight',pad_inches=.05)
    plt.close(f)
def axis(a):
    a.grid(axis='y',color='#dde4e8',lw=.6)
    a.set_axisbelow(True)
f,axs=plt.subplots(1,3,figsize=(7.1,2.65))
roads=get('road_nodes').set_index('Node')
buses=get('power_buses').set_index('bus')
def pt(r,i):
    return r.at[i,'x_km'],r.at[i,'y_km']
def edge(a,r,u,v,color,lw=.75,style='-'):
    a.plot(*zip(pt(r,u),pt(r,v)),color=color,lw=lw,ls=style,zorder=1)
for a,title in zip(axs,['(a)  Road access','(b)  Feeder','(c)  Communication']):
    a.set_title(title,fontsize=9,fontweight='bold')
    a.set_aspect('equal');a.axis('off')
    a.set_xlim(-.35,roads.x_km.max()+.4);a.set_ylim(-.35,5.35)
a=axs[0]
for j in get('road_edges').itertuples():
    if j.u<j.v:
        status=d.ROAD.get((j.u,j.v),(1,))[0]
        edge(a,roads,j.u,j.v,{0:red,1:'#9cabb5',2:gold}[status],1.6 if status!=1 else .8,'--' if status==0 else '-')
a.scatter(roads.x_km,roads.y_km,s=10,color=ink)
a.annotate('14',pt(roads,14),xytext=(-12,1),textcoords='offset points')
a=axs[1]
for j in get('power_lines').itertuples():
    edge(a,buses,j.u,j.v,ink if j.closed else '#8295ab',.8,'-' if j.closed else ':')
    if j.line in d.REPAIR:a.scatter(j.fault_x_km,j.fault_y_km,marker='x',color=red,zorder=5,s=28,lw=1.4)
a.scatter(buses.x_km,buses.y_km,color=ink,s=8)
b=buses[buses.important]
a.scatter(b.x_km,b.y_km,s=30,marker='s',color=gold,zorder=3)
a=axs[2]
for j in get('candidate_edges').itertuples():edge(a,roads,j.source,j.target,'#c1ccd2')
for j in get('stations').itertuples():
    a.scatter(j.x_km,j.y_km,color=red if j.station in d.BROKEN else ink,marker='s',s=22)
sites=get('mesh_sites')
a.scatter(sites.x_km,sites.y_km,facecolor='white',edgecolor=green,s=15,zorder=3)
jobs=get('S4_jobs')
first=get('S4_closures').iloc[0]
target=int(first.closed_line)
assert first['mode']=='remote'
jobs=jobs[jobs.end<=first.minute]
path=[int(sites[sites.role=='gateway'].road.iloc[0])]+[int(t[1:]) for t in jobs.task if t.startswith('+')]
for u,v in zip(path,path[1:]):edge(a,roads,u,v,green,2)
for u,label,off in zip(path,['G']+list(map(str,path[1:])),[(-12,0),(3,4),(4,1)]):
    a.annotate(label,pt(roads,u),xytext=off,textcoords='offset points',weight='bold')
z=get('terminals').set_index('switch_line')
edgepoints=[pt(roads,path[-1]),pt(z,target)]
a.plot(*zip(*edgepoints),color=green,lw=2)
a.annotate('S'+str(target),pt(z,target),xytext=(4,-5),textcoords='offset points')
f.subplots_adjust(wspace=.1,left=.01,right=.99,bottom=.18,top=.91)
f.legend(handles=[Line2D([],[],ls='--',color=red,label='Blocked'),Line2D([],[],color=gold,label='Slowed'),Line2D([],[],ls='',marker='x',color=red,label='Fault'),Patch(color=gold,label='Priority bus'),Patch(color=red,label='Failed station'),Line2D([],[],color=green,label='Relay path')],loc='lower center',ncol=6,frameon=False,fontsize=7,columnspacing=1)
finish(f,'01_system')
f,a=plt.subplots(figsize=(3.45,2.35))
for code,color,style in zip(['S1','S2','S3','S4'],[ink,gold,blue,green],['--',':','-.','-']):
    q=get(code+'_states')
    x=np.r_[q.start,q.end.iloc[-1]];v=np.r_[q.Q,q.Q.iloc[-1]]*100
    a.step(x,v,where='post',label=code,color=color,ls=style,lw=1.5)
    a.scatter(q.start[q.Q.diff()>0],q.Q[q.Q.diff()>0]*100,s=8,color=color,zorder=3)
    assert abs(q.end[q.Q<1].max()-get('summary').set_index('policy').at[code,'T100'])<1e-6
a.set(xlim=(0,600),ylim=(20,104),xticks=range(0,601,100),xlabel='Time after disruption (min)',ylabel='Weighted load served (%)')
a.legend(loc='lower right',ncol=2,frameon=False);axis(a)
finish(f,'02_restoration')
jobs=get('S4_jobs')
limit=int(get('summary').set_index('policy').at['S4','T100'])
f,a=plt.subplots(figsize=(3.55,2.05))
for i,k in enumerate(['C','R','E2','E1']):
    for j in jobs[jobs.team==k].itertuples():
        if j.start>=limit:continue
        a.barh(i,j.arrival-j.start,left=j.start,height=.54,color='#ccdae2')
        a.barh(i,j.end-j.arrival,left=j.arrival,height=.54,color=[green,gold,blue,ink][i])
        text=j.task.replace('R','')
        a.text((j.arrival+j.end)/2,i,text,fontsize=5.3 if j.end-j.arrival<=15 else 6.1,ha='center',va='center',color='white')
a.axvline(limit,ls='--',color=red,lw=.8)
a.set(yticks=range(4),yticklabels=['C','R','E2','E1'],xlim=(0,270),xticks=[0,50,100,150,limit,260],xlabel='Time after disruption (min)')
finish(f,'03_dispatch')
s=get('sensitivity').pivot(index='minutes',columns='budget',values='J')
f,a=plt.subplots(figsize=(3.42,2.05))
diff=s[0]-s[4]
a.bar(range(len(s)),diff,color=[green if v>=0 else red for v in diff],width=.62)
for i,v in enumerate(diff):
    a.text(i,v+(20 if v>=0 else -20),f'{v:+.1f}' if v else '0',ha='center',va='bottom' if v>=0 else 'top',fontsize=7)
a.axhline(0,color=ink,lw=.7)
a.set(xticks=range(len(s)),xticklabels=s.index,ylim=(-760,500),xlabel='C4 repair duration (min)',ylabel='Reduction in J (weighted kWh)')
axis(a);finish(f,'04_sensitivity')
