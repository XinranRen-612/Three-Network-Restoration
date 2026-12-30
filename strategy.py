"""共用仿真器。分钟计时，功率 kW，所有策略使用相同任务与电气检查。"""
from functools import lru_cache
from math import hypot
import networkx as nx
import disaster as d
import network as nw
from recovery import grid, roads, t, p, lines, stations, term, load, weight, W, net

LIMIT_MVA = 5.0   # 合成电源容量
LIMIT_KA = 0.25   # 合成统一线路热限，非原始试验系统额定值
TEAMS = ("E1","E2","R","C")
ROADS = list(d.ROAD)
TIES = set(range(33,38))

@lru_cache(None)
def check(closed):
    """校核每个新拓扑；只缓存不可变结果。单进程调用，grid 每次重设所有开关。"""
    trial=grid(closed)
    if not trial:
        return None
    live,v=trial
    src=net.res_ext_grid.iloc[0]
    current=float(net.res_line.i_ka.max())
    power=hypot(src.p_mw,src.q_mvar)
    if power>LIMIT_MVA or current>LIMIT_KA:
        return None
    return frozenset(live),v,current,power

def kw(nodes):
    return sum(load[i]*weight[i] for i in nodes)

@lru_cache(None)
def travel(remaining):
    """路段修复改变此后出发队伍的最短路。已出发的队伍沿原路径行驶。"""
    g=roads.copy()
    for u,v in g.edges:
        g[u][v]["time"]=int(g[u][v]["free_flow_time"]*d.MIN_PER_UNIT)
    for i in remaining:
        u,v=ROADS[i]
        factor,_=d.ROAD[u,v]
        for a,b in [(u,v),(v,u)]:
            if factor:
                g[a][b]["time"]*=factor
            else:
                g.remove_edge(a,b)
    return dict(nx.all_pairs_dijkstra_path_length(g,weight="time"))

@lru_cache(None)
def wireless(active):
    depth=nw.hops(nw.mesh(t,sorted(active)),t,p)
    return frozenset(i for i,h in depth.items() if h<=nw.MAX_HOPS)

def initial():
    return dict(now=0,closed=frozenset(set(range(1,33))-set(d.REPAIR)),
        faults=set(d.REPAIR),roads=set(range(len(ROADS))),broken=set(d.BROKEN),
        pos=d.BASE.copy(),busy={},remote=None,used=set(),placed={},reset=False,
        bat={i:d.BATTERY for i in stations.index},life={i:d.LIFE for i in range(1,nw.STOCK+1)},
        J=0.,ENS=0.)

def copy_state(s):
    # 字典内只放数字、元组、集合或一层字典，避免各分支互相改写
    return {k:v.copy() if isinstance(v,(dict,set)) else v for k,v in s.items()}

station_bus=stations.bus.to_dict()
fixed_station=term.fixed_station.to_dict()
def links(s):
    live=check(s["closed"])[0]
    online={i for i in s["bat"] if i not in s["broken"] and
            (s["bat"][i]>0 or station_bus[i] in live)}
    fixed={i for i in nw.SWITCH if fixed_station[i] in online}
    active=frozenset(u for u,num in s["placed"].items() if s["life"][num]>0)
    return fixed | wireless(active)

def spare(s):
    return [n for n in s["life"] if s["life"][n]>0 and n not in s["placed"].values()]

@lru_cache(None)
def gains(closed,faults):
    """只保留满足仿真约束可合闸且能立即送电的支路，不主动解环。"""
    live=check(closed)[0]
    result={}
    for i in sorted((TIES|set(d.REPAIR))-closed-faults):
        if (lines.at[i,"u"] in live)==(lines.at[i,"v"] in live):
            continue
        trial=check(closed|{i})
        if trial:
            result[i]=kw(trial[0]-live)
    return result

def operations(s):
    """线路已修完且直接合闸无解时，先逐个分联络线，再按原网恢复。负号表示分闸。"""
    if not s["reset"]:
        return gains(s["closed"],frozenset(s["faults"]))
    ties=s["closed"] & TIES
    if ties:
        i=min(ties)
        return {-i:0}
    return {i:v for i,v in gains(s["closed"],frozenset()).items() if i not in TIES}

def switched(closed,i):
    return closed-{abs(i)} if i<0 else closed|{i}

def options(s,k):
    """返回可达任务：(类型,编号,入口,行程,工时,本专业局部收益)。"""
    if k in s["busy"]:
        return []
    jobs=[]
    locked={(v[1][0],v[1][1]) for v in s["busy"].values()}
    access=travel(frozenset(s["roads"]))[s["pos"][k]]
    def add(kind,i,u,duration,value):
        if u in access and (kind,i) not in locked:
            jobs.append((kind,i,int(u),access[u],duration,value))
    if k.startswith("E"):
        benefits=operations(s)
        for i in sorted(s["faults"]):
            possible=gains(s["closed"],frozenset(s["faults"]-{i}))
            add("E",i,lines.at[i,"access"],d.REPAIR[i],possible.get(i,0))
        for i,gain in benefits.items():
            if s["remote"] and s["remote"][1]==i:
                continue
            entry=term.at[abs(i),"road"] if abs(i) in nw.SWITCH else lines.at[i,"access"]
            # 先于现场作业结束的在途遥控，按成功执行预演。完工仍需按实况校验。
            if s["remote"] and entry in access:
                due,remote=s["remote"]
                if due<s["now"]+access[entry]+d.MANUAL:
                    projected=switched(s["closed"],remote)
                    if check(projected) and not check(switched(projected,i)):
                        continue
            add("S",i,entry,d.MANUAL,gain)
    elif k=="R":
        for i in sorted(s["roads"]):
            edge=ROADS[i]
            after=travel(frozenset(s["roads"]-{i}))
            # 所有有向 OD 的新增可达对数
            new=sum(map(len,after.values()))-sum(map(len,travel(frozenset(s["roads"])).values()))
            entry=min(edge,key=lambda u:access.get(u,float("inf")))
            add("R",i,entry,d.ROAD[edge][1],new)
    else:
        before=links(s)
        for i in sorted(s["broken"]):
            future=copy_state(s)
            future["broken"].remove(i)
            add("C",i,stations.at[i,"access"],d.BROKEN[i],len(links(future)-before))
        if spare(s):
            for u in sorted(set(nw.SITES)-s["used"]):
                future=copy_state(s)
                future["placed"][u]=spare(s)[0]
                add("+",u,u,d.INSTALL,len(links(future)-before))
        elif not s["remote"] and set(nw.SITES)-s["used"]:
            for u in sorted(s["placed"]):
                if s["life"][s["placed"][u]]>d.REMOVE:
                    future=copy_state(s)
                    del future["placed"][u]
                    add("-",u,u,d.REMOVE,-len(before-links(future)))
    return jobs

def auto(s):
    """单一遥控通道。锁定现场操作的开关不再发令。"""
    if s["remote"] or any(j[0]=="-" for _,j in s["busy"].values()):
        return
    pending={j[1] for _,j in s["busy"].values() if j[0]=="S"}
    benefits=operations(s)
    if not benefits and not pending and not s["faults"] and s["closed"] & TIES and kw(check(s["closed"])[0])<W:
        s["reset"]=True
        benefits=operations(s)
    valid={i for i in benefits if abs(i) in links(s)}-pending
    if valid:
        i=max(valid,key=lambda x:(benefits[x],-x))
        s["remote"]=(s["now"]+d.REMOTE,i)

def assign(s,plan):
    for k,j in plan.items():
        assert k not in s["busy"]
        s["busy"][k]=(s["now"]+j[3]+j[4],j)
    assert len({j[:2] for _,j in s["busy"].values()})==len(s["busy"])

def advance(s,stop,trace=None):
    """推进至下一次事件。若是预测分支，仅更新状态，不写入真实日志。"""
    now=s["now"]
    live,v,current,power=check(s["closed"])
    off=[b for b in s["bat"] if b not in s["broken"] and s["bat"][b]>0
         and station_bus[b] not in live]
    on=[i for i in s["placed"].values() if s["life"][i]>0]
    times=[stop]+[end for end,_ in s["busy"].values()]
    if s["remote"]:
        times.append(s["remote"][0])
    times.extend(now+s["bat"][b] for b in off)
    times.extend(now+s["life"][i] for i in on)
    # 回收队抵达时断开中继，回收完成才释放设备
    if "C" in s["busy"]:
        end,j=s["busy"]["C"]
        if j[0]=="-" and j[1] in s["placed"]:
            times.append(end-j[4])
    end=min(times)
    dt=end-now
    lost=set(load)-live
    if trace is not None and dt:
        trace.append(dict(start=now,end=end,Q=kw(live)/W,lost_kw=sum(load[i] for i in lost),
            vmin=v,peak_ka=current,source_mva=power,control=sorted(links(s)),
            sites=sorted(s["placed"]),powered=sorted(u for u,num in s["placed"].items() if s["life"][num]>0),offline=sorted(lost),closed=sorted(s["closed"])))
    s["J"]+=kw(lost)*dt/60
    s["ENS"]+=sum(load[i] for i in lost)*dt/60
    for b in off:
        s["bat"][b]-=dt
    for i in on:
        s["life"][i]-=dt
    s["now"]=end
    if "C" in s["busy"]:
        due,j=s["busy"]["C"]
        if j[0]=="-" and end==due-j[4]:
            del s["placed"][j[1]]
    for k,(due,j) in list(s["busy"].items()):
        if due!=end:
            continue
        kind,i,u=j[:3]
        del s["busy"][k]
        s["pos"][k]=u
        if kind=="R":
            s["roads"].remove(i)
            a,b=ROADS[i]
            s["pos"][k]=b if u==a else a
        if kind=="E":
            s["faults"].remove(i)
        if kind=="C":
            s["broken"].remove(i)
        if kind=="+":
            s["placed"][i]=spare(s)[0]
            s["used"].add(i)
        if kind=="S" and check(switched(s["closed"],i)):
            s["closed"]=switched(s["closed"],i)
    if s["remote"]:
        due,i=s["remote"]
        if abs(i) not in links(s):
            s["remote"]=None
        elif end==due:
            if check(switched(s["closed"],i)):
                s["closed"]=switched(s["closed"],i)
            s["remote"]=None
    assert not s["closed"].intersection(s["faults"])
    auto(s)
