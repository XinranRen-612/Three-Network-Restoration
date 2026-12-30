"""单独输出矢量图与 600 dpi PNG。总图集另含图号及图题。"""
from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib import font_manager
import networkx as nx
import network as n
import disaster as d
from recovery import roads,t,p,tree,ties,lines,term,stations

out=Path('figures')
out.mkdir(exist_ok=True)
font=next(f for f in ['Noto Sans CJK JP','Microsoft YaHei','SimHei','PingFang SC'] if f in font_manager.get_font_names())
plt.rcParams.update({'font.family':font,'font.size':8,'axes.spines.top':False,
 'axes.spines.right':False,'axes.linewidth':.65,'lines.linewidth':1,'axes.unicode_minus':False})
black,blue,orange,green='#252c36','#1564a2','#c55415','#007661'
colors=[black,blue,orange,green]
book=PdfPages(out/'四种复电策略图集.pdf')
def page(h=3,w=7.05,**kwargs):
    f,a=plt.subplots(figsize=(w,h),**kwargs)
    f.subplots_adjust(left=.11,right=.96,top=.94,bottom=.30)
    return f,a
def save(i,title,note):
    f=plt.gcf()
    for ext in ['pdf','png']:
        f.savefig(out/f'Fig{i:02}.{ext}',dpi=600,bbox_inches='tight',pad_inches=.05)
    f.text(.5,.086,f'图 {i}　{title}',ha='center',size=9)
    f.text(.5,.022,note,ha='center',size=7.5)
    book.savefig(f)
    plt.close(f)
def edge(a,pos,uv,c=black,ls='-',lw=1):
    a.plot(*zip(*(pos[u] for u in uv)),color=c,ls=ls,lw=lw,zorder=1)
def node(a,xy,label,c=black,shape='o'):
    a.scatter(*xy,s=147,marker=shape,color=c,zorder=3)
    a.text(*xy,label,ha='center',va='center',color='white',size=7.3,zorder=4)
def blank(a):
    a.axis('off')
    a.margins(.07,.12)

# 拓扑图使用等距示意坐标，空间耦合图使用模型坐标
b={i:(i,0) for i in range(1,19)}
b.update({i:(i-17,1) for i in range(19,23)})
b.update({i:(i-20,-1) for i in range(23,26)})
b.update({i:(i-20,-1) for i in range(26,34)})
f,a=page(2.65)
for e in tree.edges:edge(a,b,e)
for (u,v),y in zip(ties,[1.5,-.42,1.95,-1.55,-1.88]):
    x1,y1=b[u];x2,y2=b[v]
    a.plot([x1,x1,x2,x2],[y1,y,y,y2],'--',color=orange,zorder=0)
for i,xy in b.items():node(a,xy,str(i),blue if i in n.KEY_BUSES else black,'s' if i==1 else 'o')
blank(a)
save(1,'IEEE 33 节点配电网拓扑','方形为电源，蓝色为重要负荷。实线为馈线，虚线为常开联络线。')
r=dict(enumerate([(0,6),(4,6),(0,5),(1,5),(2,5),(4,5),(5,4),(4,4),(2,4),(2,3),(1,3),(0,3),(0,0),(1,2),(2,2),(4,3),(4,2),(5,3),(4,1),(4,0),(3,0),(3,1),(1,1),(1,0)],1))
streets=roads.to_undirected()
f,a=page(4.45,4.4)
for e in streets.edges:edge(a,r,e)
for i,xy in r.items():node(a,xy,i,blue)
blank(a)
save(2,'Sioux Falls 交通网络拓扑','24 个路口、38 对双向路段。图中距离不表示行驶时间。')
f,axes=page(3.95,ncols=2)
a,h=axes
for i in range(1,9):
    y=8-i
    a.plot([0,1],[3.5,y],color=black)
    node(a,(1,y),'C'+str(i),blue)
    a.text(1.23,y,'、'.join('S'+str(j) for j in term.index[term.fixed_station==i]) or '—',va='center')
node(a,(0,3.5),'G',black,'s')
a.set_xlim(-.3,2.6)
for e in n.mesh(t,n.SITES).edges:edge(h,r,e,green,'--')
for i in n.SITES:node(h,r[i],i,green)
node(h,r[11],'G',black,'s')
for ax,title in zip(axes,['(a) 固定站及接入终端','(b) Mesh 候选链路']):
    blank(ax);ax.set_title(title,size=8)
save(3,'固定通信网络与 Mesh 候选部署位置','G 为网关，C 为固定站，S 为开关终端。右图数字为候选路口，虚线仅表示可建链。')
f,a=page(4.6,subplot_kw={'projection':'3d'})
f.subplots_adjust(bottom=.12,top=1)
a.set_proj_type('ortho')
def layer(pos,edges,z,c,marker='o'):
    for u,v in edges:a.plot(*zip(pos[u],pos[v]),[z,z],color=c,lw=.85)
    a.scatter(*zip(*pos.values()),z,s=10,color=c,marker=marker)
layer(t,streets.edges,0,black)
layer(p,tree.edges,1,blue)
layer({i:t[i] for i in [11]+n.SITES},n.mesh(t,n.SITES).edges,2,green)
for i,j in stations.iterrows():
    x,y=p[int(j.bus)]
    a.scatter(x,y,2,marker='s',color=orange,s=18)
    a.plot([x,x],[y,y],[1,2],':',color=orange)
for i in d.REPAIR:
    v=lines.loc[i]
    a.plot(*zip(t[int(v.access)],(v.fault_x_km,v.fault_y_km)),[0,1],ls='--',color='gray')
for i,title in enumerate(['交通网','配电网','通信网']):a.text(-.95,0,i,title)
a.set_box_aspect((4,5,5),zoom=1.13);a.view_init(20,-65);a.set_axis_off()
save(4,'三网分层耦合拓扑','灰虚线为故障作业入口映射，橙点线为固定站供电依赖。通信层省略固定站回传线。')
f,axes=page(3.45,ncols=3)
for ax,title in zip(axes,['(a) 故障线路','(b) 受损道路','(c) 失效固定站']):
    blank(ax);ax.set_title(title,size=8)
    ax.set(xlim=(-.3,3.35),ylim=(-.3,5.3))
    for e in streets.edges:edge(ax,t,e,'#c2c7cd',lw=.7)
for i,l in lines.iloc[:32].iterrows():
    edge(axes[0],p,(l.u,l.v),orange if i in d.REPAIR else blue,lw=2 if i in d.REPAIR else .7)
    if i in d.REPAIR:node(axes[0],(l.fault_x_km,l.fault_y_km),i,orange)
for e,(factor,_) in d.ROAD.items():edge(axes[1],t,e,orange if not factor else blue,'-' if not factor else '--',2)
for i in {x for e in d.ROAD for x in e}:
    axes[1].annotate(str(i),t[i],xytext=((-9,2) if i in [10,11,14,4,23,16] else (2,2)),textcoords='offset points',size=7)
for i,v in stations.iterrows():node(axes[2],p[int(v.bus)],'C'+str(i),orange if i in d.BROKEN else black)
save(5,'灾后初始故障分布','橙色表示线路故障、道路封闭或固定站失效。图 (b) 蓝色虚线表示通行时间加倍。')
from matplotlib.patches import Patch
from matplotlib.ticker import MultipleLocator
M=pd.read_csv(n.OUT/'summary.csv').set_index('policy')
P=list(M.index)
def read(s,k):return pd.read_csv(n.OUT/f'{s}_{k}.csv')
def timeaxis(a):
    a.set_xlim(0,640)
    a.xaxis.set_major_locator(MultipleLocator(60))
    a.set_xlabel('灾后时间 (min)')
    a.set_axisbelow(True)
    a.grid(axis='x',lw=.4,color='#ddd')
f,axes=page(3.5,ncols=2,sharey=True)
f.subplots_adjust(top=.81,bottom=.30,left=.1,right=.98,wspace=.10)
for ax,limit,step in zip(axes,[160,600],[30,100]):
    for i,s in enumerate(P):
        x=read(s,'states')
        x=x[x.Q.diff()!=0]
        ax.step([*x.start,640],[*x.Q*100,100],where='post',ls=['-', '--','-.',':'][i],
                marker='os^D'[i],markevery=list(range(len(x))),markersize=3.5,mfc='white',
                label=s+[' 独立',' 电力—交通',' 电力—通信',' 三网'][i],color=colors[i],lw=1.25)
    ax.set(xlim=(0,limit),ylim=(0,108),xlabel='灾后时间 (min)')
    ax.xaxis.set_major_locator(MultipleLocator(step))
    ax.grid(lw=.4,color='#ddd')
    ax.set_axisbelow(True)
axes[0].set_ylabel('加权供电水平 (%)')
axes[0].set_title('(a) 前 160 min',size=8)
axes[1].set_title('(b) 全部复电过程',size=8)
f.legend(*axes[0].get_legend_handles_labels(),ncol=4,loc='upper center',frameon=False)
save(6,'四种策略下的加权供电水平','供电水平按事件时刻阶跃变化。S1 与 S3 自第 257 分钟起重合，累计损失按完整 24 h 计算。')
f,axes=page(6.55,nrows=4,sharex=True)
f.subplots_adjust(hspace=.34,bottom=.17)
for i,(a,s) in enumerate(zip(axes,P)):
    y=read(s,'jobs')
    keys=['E1','E2','R','C']
    for j in y.itertuples():
        k=keys.index(j.team)
        a.barh(k,j.arrival-j.start,left=j.start,color='#d4d8de',height=.7)
        wait=j.task.startswith('wait')
        a.barh(k,j.end-j.arrival,left=j.arrival,height=.7,color='white' if wait else [blue,blue,black,green][k],
               hatch='////' if wait else None,edgecolor=orange if wait else 'white',lw=.3)
        if not wait and j.end-j.arrival>=43:
            a.text((j.arrival+j.end)/2,k,j.task.removeprefix('R'),ha='center',va='center',size=7,color='white')
    a.axvline(M.loc[s,'T100'],ls='--',color=orange,lw=1)
    a.set_yticks(range(4),keys)
    a.invert_yaxis()
    timeaxis(a)
    if i<3:a.set_xlabel('')
    a.text(-.1,.48,s,transform=a.transAxes,weight='bold')
axes[0].legend(handles=[Patch(color='#d4d8de',label='行驶'),Patch(facecolor='white',edgecolor=orange,hatch='////',label='等路'),
    Patch(color=blue,label='电力'),Patch(color=black,label='清障'),Patch(color=green,label='通信')],loc='lower center',bbox_to_anchor=(.5,1),ncol=5,frameon=False)
save(7,'四种策略下三类抢修队伍的调度甘特图','E1、E2 为电力队，R 为清障队，C 为通信队。竖虚线为全复电时刻，空白表示未派工。')
f,a=page(3.25)
f.subplots_adjust(left=.15,right=.97,bottom=.30,top=.84)
x=read('S3','jobs')
for y,u in enumerate([10,19]):
    j=x[x.task=='+'+str(u)].iloc[0]
    k=x[x.task=='-'+str(u)].iloc[0]
    off=min(j.end+d.LIFE,k.arrival)
    for start,end,c in [(j.arrival,j.end,blue),(j.end,off,green),(off,k.arrival,'#cdd3dc'),(k.arrival,k.end,orange)]:
        a.barh(y,end-start,left=start,height=.55,color=c)
    a.text((j.end+off)/2,y,f'{j.end}–{off} min',ha='center',va='center',color='white')
    a.text((off+k.arrival)/2,y,str(k.arrival-off)+' min',ha='center',va='center',fontsize=7)
start=int(x[x.task.str.startswith('+')].end.max())
stop=int(min((x[x.task.str.startswith('+')].end+d.LIFE).min(),x[x.task.str.startswith('-')].arrival.min()))
a.barh(2,stop-start,left=start,height=.55,color=black)
a.text((start+stop)/2,2,f'{start}–{stop} min',ha='center',va='center',color='white')
a.set_yticks(range(3),['T10 中继','T19 中继','双中继通道'])
a.set_ylim(2.6,-.6)
timeaxis(a)
a.legend(handles=[Patch(color=c,label=l) for c,l in zip([blue,green,'#cdd3dc',orange,black],['安装','带电','耗尽待收','回收','通道可用'])],frameon=False,ncol=5,loc='lower center',bbox_to_anchor=(.5,1))
save(8,'S3 中继供电、通道可用与回收时序','双中继通道指网关经 T10、T19 至终端 35 的无线链路。S1、S2、S4 均未投放中继。')
# 按专业绘制候选任务的边际复电收益。正负值均保留。
scores=read('S4','scores')
jobs=read('S4','jobs')
f,axes=page(4.2,ncols=3)
f.subplots_adjust(left=.135,right=.98,bottom=.24,top=.92,wspace=.74)
for ax,ks,title in zip(axes,[['E1','E2'],['R'],['C']],['(a) 电力','(b) 道路','(c) 通信']):
    sub=scores[scores.team.isin(ks)]
    labels=[]
    for y,j in enumerate(sub.itertuples()):
        chosen=((jobs.start==j.minute)&(jobs.team==j.team)&(jobs.task==j.task)).any()
        labels.append(f'{j.minute} {j.team if len(ks)>1 else ""} {j.task}')
        ax.hlines(y,0,j.I,color=blue,lw=.8)
        ax.plot(j.I,y,'o' if chosen else 's',ms=4,mec=orange if chosen else black,
                mfc=orange if chosen else 'white')
    ax.set_yticks(range(len(labels)),labels,fontsize=7)
    ax.invert_yaxis()
    ax.set_title(title,fontsize=8)
    ax.axvline(0,lw=.5,c='gray',zorder=0)
    ax.set_xlabel('边际复电收益 (kW)')
    ax.spines['left'].set_visible(False)
    ax.tick_params(axis='y',length=0)
save(9,'三网联合决策中各时刻的候选任务与边际复电收益','纵轴为派工时刻 (min) 及任务编号。实心圆为选中项，空心方块为未选项。各专业横轴尺度不同。')
f,a=page(3.25)
for i,s in enumerate(P):
    for j,col in enumerate(['wait_E','wait_C']):
        v=M.loc[s,col];y=i+j*.33
        a.barh(y,v,height=.31,color=[blue,green][j],label=['电力队','通信队'][j] if not i else None)
        a.text(v+2,y,str(v),va='center')
a.set_yticks([i+.165 for i in range(4)],P);a.invert_yaxis()
a.set_xlim(0,200);a.legend(frameon=False,loc='lower right')
a.set_xlabel('受阻等待时间 (队·min)')
save(10,'作业入口封闭引起的等待时间','仅统计任务已确定但道路不可达的等待。各队的等待分钟分别累计，不含行驶、施工及空闲。')
f,a=page(3.35)
for i,s in enumerate(P):
    v,w=M.loc[s,['T90','T100']]
    a.plot([v,w],[i,i],color=colors[i])
    for u,sym,dx in [(v,'o',-23),(w,'s',23)]:
        a.plot(u,i,sym,color=colors[i]);a.text(u+dx,i,str(int(u)),ha='center',va='center')
a.set_yticks(range(4),P);a.set_ylim(3.6,-.6);timeaxis(a)
save(11,'四种策略的阶段复电时刻','圆点和方块分别表示持续达到 90% 和 100% 加权供电水平的时刻。')
f,a=page(3.4)
for i,s in enumerate(P):
    v=M.loc[s,'J']
    a.barh(i,v,color=colors[i],height=.48)
    a.text(v+180,i,f'{v:,.1f}',va='center')
a.set_yticks(range(4),P);a.invert_yaxis()
a.set_xlabel('加权累计失供电量 (kWh)');a.set_xlim(0,17300)
save(12,'同一初始灾损下的加权累计失供电量','由完整 24 h 内未恢复的加权负荷逐段积分得到。横轴从零开始。')
book.close()
