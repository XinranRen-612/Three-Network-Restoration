# 配电网灾后协同恢复 · 单步前瞻版

本分支包含 33 节点馈线、Sioux Falls 有向路网、固定站与无线中继的合成算例。用于教学及仿真实验。输入数据目录随代码提供。未包含论文稿。

## 一键复算

在 Python 3.12 环境中进入本目录。建议使用独立虚拟环境。不要使用 python -O，核验依赖断言。

```bash
python -m pip install -r requirements.txt
python run.py
```

程序依次运行建网、五组基准调度、十二次工时对照、日志核验、绘图。生成的 results 和 figures 为本地输出，再次运行会覆盖同名输出。不要并行写入同一目录。检查结果应以 350 intervals checked 和 repeated baseline identical 结束，之后开始绘图。修改场景后，基准数值可能改变。

## 从哪里读起

1. disaster.py 定义队列、损坏集合、工时、设备寿命与基地。network.py 设置网关、候选中继与坐标映射。支路编号是 case33bw 的行索引加一。
2. recovery.py 校核无环拓扑和交流潮流。strategy.py 管理开关、行驶、备电和离散事件。检查失败的候选合闸不能送电。Dijkstra 求最短路，BFS 计算无线跳数。
3. policy.py 根据操作需求和可达性从候选路径推荐下一台中继，不绑定目标开关、投放点或特定受阻路口。只保留首选路径的下一项。参考规则不会穷举全局通信选址。
4. joint.py 的 search 对当前候选联合派工逐项续排，后续按 reference 仿真到全复电或 24 小时，先比较加权损失，再比较结束时间。只执行首步。search 没有多层束搜索。
5. experiment.py 执行 S1（固定队列）、S2（交通协调）、S3（通信协调）、Base（三网规则）和 S4（三网单步前瞻）。均保留物理上可用的自动遥控。S4 与 Base 比较可分离调度方法差异。sweep.py 对照 C4 工时 30 至 180 分钟、便携设备库存 0 与 4。零台仍能使用固定站与网关直连。
6. verify.py 根据状态日志重算交流潮流、行驶、控制链路和两类损失。plot.py 从核验后的文件生成对应论文基准的 PNG 与矢量 PDF。图例和坐标轴按当前算例设计。

## 输出解释

- summary.csv 和 sensitivity.csv 位于 results 下。J 为加权失供电量，ENS 为普通失供电量，单位 kWh。Q0 为初始加权供电率，R 为 1−J/(24W)，W=5115 加权 kW。T90、T100 为加权供电率持续达标时刻，单位 min。
- jobs 为派工，+ 和 - 表示部署、回收，S 为现场开关，E 为线路修复。wait 仅指受阻队首显式等待，不等于全部闲置时间。priority 记录每次决策快照，同一条在途指令可能多次出现。实际闭合时刻以 closures 为准。
- states 为左闭右开区间。scores 中的 J_trial 是固定单项任务后按参考规则续排的预测值，不是最终滚动结果。t90_b4 表示 C4 工时 90 分钟、4 台设备。
- 本例 S4 的 J=8698.92，T90=173，T100=214。Base 的 J=10578.58，T100=509。工时 120 分钟时允许中继的表现反而较差。候选筛选和参考策略影响结果，不能保证全局最优。
- 只验证随附确定性场景。潮流检查不替代保护配合和现场安全规程。改变损坏集合时同步修改队列、验证条件及图表范围。算例要求时限内全复电且能回收设备。

路网数据来源 https://github.com/bstabler/TransportationNetworks/tree/master/SiouxFalls 。空间叠置、道路折算、维修参数、通信半径与容量上限是研究假设。Rollout 方法参考 Bertsekas, Tsitsiklis and Wu, Journal of Heuristics 3, 245–262 (1997)。
