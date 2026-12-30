"""第一阶段：构建三网，导出数据。运行 python network.py，无需联网。"""
from pathlib import Path
from itertools import combinations
from math import cos, radians, dist
import networkx as nx
import pandas as pd
import pandapower.networks as pn

ROOT = Path(__file__).resolve().parent
DATA, OUT = ROOT / "data", ROOT / "results"
HEIGHT = 5.0       # 合成区域南北跨度，km；不改变原始道路时间和电气参数
RADIUS = 1.0       # 各类 Mesh 无线链路的最大距离，km
MAX_HOPS = 4       # 包含终端接入和最后一跳到网关
STOCK = 4
KEY_BUSES = [6, 18, 30]
GATE = 11          # 网关所在路口
SITES = [3, 4, 5, 6, 8, 10, 12, 14, 16, 18, 19, 23]
STATIONS = [2, 4, 6, 12, 16, 27, 31, 33]  # 固定站各自的供电母线
# 线路号: 开关安装在哪一端。前5项为分段开关，后5项为联络开关。
SWITCH = {2:2, 4:4, 6:6, 13:13, 27:27, 33:8, 34:9, 35:12, 36:18, 37:29}

def save(rows, name):
    """保存表格，Excel 可直接打开中文。"""
    OUT.mkdir(exist_ok=True)
    pd.DataFrame(rows).to_csv(OUT / (name + ".csv"), index=False,
                              encoding="utf-8-sig", float_format="%.9g")

def roads():
    """读入原始 TNTP 数据，返回有向图及路口平面坐标。"""
    nodes = pd.read_csv(DATA / "SiouxFalls_node.tntp", sep=r"\s+")
    scale = HEIGHT / (nodes.Y.max() - nodes.Y.min())
    nodes["x_km"] = (nodes.X - nodes.X.min()) * cos(radians(nodes.Y.mean())) * scale
    nodes["y_km"] = (nodes.Y - nodes.Y.min()) * scale
    xy = {r.Node:(r.x_km, r.y_km) for r in nodes.itertuples()}
    cols = "u v capacity length free_flow_time b power speed toll link_type".split()
    lines = (DATA / "SiouxFalls_net.tntp").read_text().splitlines()
    start = next(i for i,s in enumerate(lines) if "init_node" in s.lower())
    edges = pd.read_csv(DATA / "SiouxFalls_net.tntp", sep=r"\s+", skiprows=start+1,
                        names=cols+["end"]).drop(columns="end")
    edges["status"] = "normal"
    graph = nx.from_pandas_edgelist(edges, "u", "v", edge_attr=True, create_using=nx.DiGraph())
    save(nodes.drop(columns=";"), "road_nodes")
    save(edges, "road_edges")
    return graph, xy

def nearest(point, xy):
    return min(xy, key=lambda i: dist(point, xy[i]))

def power(t):
    """t 为交通坐标。返回原始算例、正常配电图、联络线、母线坐标。"""
    net = pn.case33bw()
    # 以下空间嵌入为本文假设。整数为路口，(u,v,f)为从u到v沿直线走f比例。
    layout = [
        1,3,4,11,(11,14,.5),14,23,24,(24,21,.5),21,(21,20,.5),20,
        19,17,16,18,(18,7,.5),7,                    # P1—P18
        12,(12,13,.33),(12,13,.66),13,              # P19—P22
        5,(5,6,.36),(5,6,.69),                     # P23—P25
        (14,15,.5),15,10,(9,8,.52),8,(8,6,.5),6,2  # P26—P33
    ]
    xy = {}
    for i, loc in enumerate(layout, 1):
        if isinstance(loc, int):
            xy[i] = t[loc]
        else:
            u,v,f = loc
            xy[i] = tuple(x + f*(y-x) for x,y in zip(t[u], t[v]))
    graph, ties, buses, lines = nx.Graph(), [], [], []
    for i, (x,y) in xy.items():
        load = net.load[net.load.bus == i-1]
        buses.append(dict(bus=i, pp_bus=i-1, x_km=x, y_km=y, access=nearest((x,y),t),
                          p_kw=1000*load.p_mw.sum(), q_kvar=1000*load.q_mvar.sum(),
                          important=i in KEY_BUSES, vn_kv=net.bus.at[i-1,"vn_kv"]))
    for j,r in net.line.iterrows():
        u,v = int(r.from_bus)+1, int(r.to_bus)+1
        # 故障位于线路中点是仿真假设；作业入口为最近路口。
        x,y = [(a+b)/2 for a,b in zip(xy[u],xy[v])]
        lines.append(dict(line=j+1, pp_line=j, u=u, v=v, closed=r.in_service,
                          r_ohm=r.r_ohm_per_km*r.length_km, x_ohm=r.x_ohm_per_km*r.length_km,
                          fault_x_km=x, fault_y_km=y, access=nearest((x,y),t)))
        if r.in_service:
            graph.add_edge(u,v,line=j+1)
        else:
            ties.append((u,v))
    save(buses,"power_buses")
    save(lines,"power_lines")
    return net, graph, ties, xy

def mesh(t, selected):
    """仅装入网关和指定站点。在候选图中用全部站点，在运行图中只用已投放站点。"""
    graph = nx.Graph()
    graph.add_nodes_from([GATE] + list(selected))
    for u,v in combinations(graph.nodes,2):
        if dist(t[u],t[v]) <= RADIUS:
            graph.add_edge(u,v)
    return graph

def hops(graph, t, p):
    """从网关搜索中继，再加上到终端的最后一跳。终端不能为别的终端转发。"""
    depth = nx.single_source_shortest_path_length(graph,GATE)
    result = {}
    for s,bus in SWITCH.items():
        paths = [h+1 for i,h in depth.items() if dist(t[i],p[bus]) <= RADIUS]
        result[s] = min(paths,default=float("inf"))
    return result

def communication(t,p):
    """固定站点以独立有线回传接入网关。图示链路表示灾前接入关系。"""
    fixed = {i:p[b] for i,b in enumerate(STATIONS,1)}
    fixed_net = nx.Graph()
    for i in fixed:
        fixed_net.add_edge("C"+str(i),"G",kind="backhaul")
    terminals = []
    for s,b in SWITCH.items():
        c = nearest(p[b], fixed)
        fixed_net.add_edge("S"+str(s),"C"+str(c),kind="access")
        terminals.append(dict(switch_line=s,bus=b,road=nearest(p[b],t),fixed_station=c,
                              fixed_distance_km=dist(p[b],fixed[c]),x_km=p[b][0],y_km=p[b][1]))
    save(terminals,"terminals")
    save([dict(station=i,bus=b,access=nearest(p[b],t),x_km=p[b][0],y_km=p[b][1])
          for i,b in enumerate(STATIONS,1)],"stations")
    save(nx.to_pandas_edgelist(fixed_net),"fixed_links")
    candidate = mesh(t,SITES)
    initial = mesh(t,[])  # 初始没有投放中继，网关仍可直接服务附近终端
    save([dict(road=i,role="gateway" if i==GATE else "candidate",x_km=t[i][0],y_km=t[i][1],
               active=i==GATE) for i in candidate],"mesh_sites")
    save(nx.to_pandas_edgelist(candidate),"candidate_edges")
    return fixed_net,candidate,initial

def main():
    tgraph,t = roads()
    net,g,ties,p = power(t)
    fixed,candidate,initial = communication(t,p)
    assert len(g)==33 and g.number_of_edges()==32 and len(ties)==5 and nx.is_tree(g)
    assert abs(net.load.p_mw.sum()*1000-3715)<1e-6
    assert abs(net.load.q_mvar.sum()*1000-2300)<1e-6
    assert len(tgraph)==24 and tgraph.number_of_edges()==76 and nx.is_strongly_connected(tgraph)
    assert set(tgraph)==set(t) and set(g)==set(p) and len(set(p.values()))==33
    assert len(set(SITES))==12 and GATE not in SITES and set(candidate)<=set(t)
    assert 0<=STOCK<=len(SITES) and len(initial)==1 and nx.is_connected(fixed)
    assert len(STATIONS)==8 and set(STATIONS)<=set(p)
    assert len(SWITCH)==10 and all(0<=y<=HEIGHT+1e-9 and x>=0 for x,y in [*t.values(),*p.values()])
    assert all(tgraph.has_edge(v,u) for u,v in tgraph.edges)
    assert set(ties)=={(21,8),(9,15),(12,22),(18,33),(25,29)}
    for s,b in SWITCH.items():
        edge = net.line.loc[s-1]
        assert b in (edge.from_bus+1,edge.to_bus+1)
    for name in ["power_buses","power_lines","stations"]:
        assert set(pd.read_csv(OUT/(name+".csv")).access)<=set(t)
    print("三网基础数据检查通过，基准库存4台，工时实验另设零台对照。")

if __name__=="__main__":
    main()
