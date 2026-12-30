"""基础数据与交流潮流校核。运行入口为 experiment.py。"""
import networkx as nx
import pandas as pd
import pandapower as pp
import network as nw
import disaster as d

# 只加载一次原始数据。每个方案独立创建路况、库存、故障与开关状态。
roads,t = nw.roads()
net,tree,ties,p = nw.power(t)
nw.communication(t,p)
def table(name,key):
    return pd.read_csv(nw.OUT/(name+".csv")).set_index(key)
buses = table("power_buses","bus")
lines = table("power_lines","line")
stations = table("stations","station")
term = table("terminals","switch_line")
load = buses.p_kw.to_dict()
weight = {i: (5 if i in nw.KEY_BUSES else 1) for i in load}
W = sum(load[i]*weight[i] for i in load)

def grid(closed):
    """校验无环、潮流收敛和 0.90—1.10 pu 电压，返回可供母线及最低电压。"""
    graph = nx.Graph()
    graph.add_nodes_from(load)
    graph.add_edges_from((lines.at[i,"u"],lines.at[i,"v"]) for i in closed)
    if not nx.is_forest(graph):
        return None
    live = nx.node_connected_component(graph,1)
    net.line["in_service"] = [j+1 in closed for j in net.line.index]
    try:
        pp.runpp(net,numba=False,init="flat",check_connectivity=True)
    except pp.LoadflowNotConverged:
        return None
    v = net.res_bus.vm_pu.dropna()
    if set(v.index+1)!=live or v.min()<.90 or v.max()>1.10:
        return None
    return live,float(v.min())

