# 配电网、交通网与通信网灾后协同恢复

在同一灾损场景下比较四种复电策略。配电网采用 pandapower 的 IEEE 33 节点算例，交通网采用 data 目录中的 Sioux Falls 路网。三网空间位置和通信参数为合成假设。

## 运行

使用 Python 3.12，在仓库根目录依次执行。绘图需要安装中文字体，如微软雅黑或 Noto Sans CJK JP。

```bash
python -m pip install -r requirements.txt
python network.py
python experiment.py
python verify.py
python plot.py
```

结果汇总见 results/summary.csv，图表保存在 figures/。

## S4 首轮通信派工复算

```bash
python compare.py
python forecast_check.py
```

先查看 runs/summary.csv 中的滚动重算结果，再用 runs/forecast_jobs.csv 检查首轮预案。预案预测值与实际滚动执行值分别统计。时间单位为分钟，目标值 J 为加权未供电量（kWh）。
