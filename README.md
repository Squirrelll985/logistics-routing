# 电商物流配送路径规划系统

用教学合成的仓库、中转站、配送点和订单演示 Dijkstra 最短路、配送时间窗和拥堵重规划。使用 Python 3.10 或更新版本。

## 系统截图

**配送路网**

![配送路网](docs/screenshots/network.jpg)

**距离优先路径**

![距离优先路径](docs/screenshots/route.jpg)

**拥堵与紧急订单重规划**

![拥堵与紧急订单重规划](docs/screenshots/replan.jpg)

## 运行

~~~powershell
python src/物流配送路径规划系统.py --demo
python -m unittest discover -s tests -v
~~~

示例包含 30 个节点、180 条有向边和 25 个订单。装有 Tkinter 时，去掉 --demo 即可打开界面。用 python data/generate_config.py 可以重新生成同一套数据。可尝试给某条道路增加时间成本，再比较不同目标下的路线。
