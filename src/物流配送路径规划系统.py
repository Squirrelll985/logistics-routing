"""电商物流配送路径规划系统
数据结构课程设计第 2 题：图、Dijkstra、动态订单和拥堵重规划。
"""
from __future__ import annotations

import argparse
import json
import math
import tkinter as tk
from dataclasses import dataclass, field
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Dict, Iterable, List, Optional, Tuple


@dataclass
class Node:
    id: str
    name: str
    type: str
    x: float
    y: float


@dataclass
class Edge:
    id: str
    source: str
    target: str
    distance_km: float
    time_min: float
    cost_yuan: float
    status: str = "畅通"

    def weight(self, mode: str) -> float:
        if mode == "distance":
            return self.distance_km
        if mode == "cost":
            return self.cost_yuan
        if mode == "time":
            return self.time_min
        raise ValueError(f"未知权重模式: {mode}")


@dataclass
class Order:
    id: str
    destination: str
    quantity: int
    window_start: str
    window_end: str
    priority: str = "normal"
    penalty: float = 0.0

    @property
    def urgent(self) -> bool:
        return self.priority == "urgent"


@dataclass
class RouteResult:
    mode: str
    path: List[str]
    distance_km: float
    time_min: float
    cost_yuan: float
    delivered: List[str]
    late: List[str]
    penalty: float
    replanned: bool = False


class LogisticsGraph:
    """有向带权图：邻接表用于算法，邻接矩阵用于展示和快速查询。"""

    def __init__(self) -> None:
        self.nodes: Dict[str, Node] = {}
        self.edges: Dict[str, Edge] = {}
        self.adjacency: Dict[str, List[str]] = {}
        self.matrix: Dict[str, Dict[str, Optional[str]]] = {}
        self.replan_required = False

    @classmethod
    def from_config(cls, config: dict) -> "LogisticsGraph":
        g = cls()
        for item in config["nodes"]:
            g.add_node(Node(**item))
        for item in config["edges"]:
            g.add_edge(Edge(id=item["id"], source=item["from"], target=item["to"],
                            distance_km=item["distance_km"], time_min=item["time_min"],
                            cost_yuan=item["cost_yuan"], status=item.get("status", "畅通")))
        return g

    def add_node(self, node: Node) -> None:
        if node.id in self.nodes:
            raise ValueError(f"节点已存在: {node.id}")
        self.nodes[node.id] = node
        self.adjacency[node.id] = []
        for row in self.matrix.values(): row[node.id] = None
        self.matrix[node.id] = {node_id: None for node_id in self.nodes}

    def remove_node(self, node_id: str) -> None:
        if node_id not in self.nodes: return
        for edge_id in list(self.edges):
            e = self.edges[edge_id]
            if e.source == node_id or e.target == node_id: self.remove_edge(edge_id)
        self.nodes.pop(node_id); self.adjacency.pop(node_id, None); self.matrix.pop(node_id, None)
        for row in self.matrix.values(): row.pop(node_id, None)

    def add_edge(self, edge: Edge) -> None:
        if edge.id in self.edges: raise ValueError(f"路径已存在: {edge.id}")
        if edge.source not in self.nodes or edge.target not in self.nodes: raise ValueError("路径端点不存在")
        self.edges[edge.id] = edge
        self.adjacency[edge.source].append(edge.id)
        self.matrix[edge.source][edge.target] = edge.id

    def remove_edge(self, edge_id: str) -> None:
        e = self.edges.pop(edge_id, None)
        if not e: return
        if edge_id in self.adjacency.get(e.source, []): self.adjacency[e.source].remove(edge_id)
        if e.source in self.matrix and e.target in self.matrix[e.source]: self.matrix[e.source][e.target] = None

    def neighbors(self, node_id: str) -> Iterable[Edge]:
        return (self.edges[eid] for eid in self.adjacency.get(node_id, []))

    def shortest_path(self, source: str, target: str, mode: str = "distance") -> Tuple[List[str], float]:
        """Dijkstra 单源最短路径，返回节点序列和对应权重总和。"""
        if source not in self.nodes or target not in self.nodes: return [], math.inf
        dist={node_id: math.inf for node_id in self.nodes}; prev: Dict[str, Tuple[str,str]]={}
        dist[source]=0.0; unseen=set(self.nodes)
        while unseen:
            current=min(unseen,key=lambda n:dist[n]); unseen.remove(current)
            if dist[current] == math.inf or current == target: break
            for edge in self.neighbors(current):
                if edge.status == "封闭": continue
                candidate=dist[current]+edge.weight(mode)
                if candidate < dist[edge.target]:
                    dist[edge.target]=candidate; prev[edge.target]=(current,edge.id)
        if dist[target] == math.inf: return [], math.inf
        path=[target]
        while path[-1] != source: path.append(prev[path[-1]][0])
        return list(reversed(path)), dist[target]

    def path_metrics(self, path: List[str]) -> Tuple[float,float,float]:
        total=[0.0,0.0,0.0]
        for a,b in zip(path,path[1:]):
            eid=self.matrix[a][b]
            if not eid: continue
            edge=self.edges[eid]
            total[0]+=edge.distance_km; total[1]+=edge.time_min; total[2]+=edge.cost_yuan
        return tuple(round(v,2) for v in total)

    def update_traffic(self, edge_id: str, factor: float, status: str = "拥堵") -> bool:
        if edge_id not in self.edges: raise KeyError(edge_id)
        if factor <= 0: raise ValueError("变化系数必须大于 0")
        edge=self.edges[edge_id]; before=edge.time_min; edge.time_min=round(before*factor,1); edge.status=status
        changed=(edge.time_min-before)/before >= 0.2
        self.replan_required = self.replan_required or changed
        return changed

    def adjacency_list_text(self, limit: int = 8) -> str:
        lines=[]
        for node_id in list(self.nodes)[:limit]:
            targets=[f"{self.edges[eid].target}({eid})" for eid in self.adjacency[node_id][:6]]
            lines.append(f"{node_id}: " + ", ".join(targets))
        return "\n".join(lines)


class LogisticsPlanner:
    def __init__(self, config: dict):
        self.config=config
        self.graph=LogisticsGraph.from_config(config)
        self.vehicle=config["vehicle"]
        self.orders: Dict[str,Order]={item["id"]:Order(**item) for item in config["orders"]}
        self.last_result: Optional[RouteResult]=None

    @staticmethod
    def _minutes(value: str) -> int:
        hour,minute=map(int,value.split(":")); return hour*60+minute

    def insert_order(self, order: Order) -> None:
        if order.destination not in self.graph.nodes: raise ValueError("订单目标节点不存在")
        self.orders[order.id]=order

    def plan_route(self, mode: str = "distance") -> RouteResult:
        if mode not in ("distance","cost"): raise ValueError("mode 只能是 distance 或 cost")
        warehouse=self.vehicle["start_warehouse"]; current=warehouse; load=0
        pending=list(self.orders.values()); route=[warehouse]; delivered=[]; late=[]
        total_distance=total_time=total_cost=penalty=0.0; now=self._minutes(self.vehicle["start_time"])
        while pending:
            feasible=[o for o in pending if load+o.quantity <= self.vehicle["capacity"]]
            if not feasible:
                back,_=self.graph.shortest_path(current,warehouse,mode)
                if len(back)>1:
                    d,t,c=self._metrics_for_segment(back); route.extend(back[1:]); total_distance+=d; total_time+=t; total_cost+=c; now+=t
                current=warehouse; load=0; continue
            candidates=[]
            for order in feasible:
                path,_=self.graph.shortest_path(current,order.destination,mode)
                if not path: continue
                metrics=self._metrics_for_segment(path)
                end=self._minutes(order.window_end)
                key=(0 if order.urgent else 1, end, metrics[0] if mode=="distance" else metrics[2])
                candidates.append((key,order,path,metrics))
            if not candidates: break
            _,order,path,(d,t,c)=min(candidates,key=lambda x:x[0])
            route.extend(path[1:]); total_distance+=d; total_time+=t; total_cost+=c; now+=t
            if now > self._minutes(order.window_end):
                order.penalty=round((now-self._minutes(order.window_end))*2.0,2); late.append(order.id); penalty+=order.penalty
            delivered.append(order.id); load+=order.quantity; pending.remove(order); current=order.destination
        back,_=self.graph.shortest_path(current,warehouse,mode)
        if len(back)>1:
            d,t,c=self._metrics_for_segment(back); route.extend(back[1:]); total_distance+=d; total_time+=t; total_cost+=c
        result=RouteResult(mode,route,round(total_distance,2),round(total_time,2),round(total_cost,2),delivered,late,round(penalty,2),self.graph.replan_required)
        self.graph.replan_required=False; self.last_result=result; return result

    def _metrics_for_segment(self,path: List[str]) -> Tuple[float,float,float]:
        return self.graph.path_metrics(path)


def load_config(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def run_demo(config_path: Path) -> None:
    planner=LogisticsPlanner(load_config(config_path)); g=planner.graph
    print("=== 电商物流配送路径规划系统演示 ===")
    print(f"节点数: {len(g.nodes)}（仓库 2，中转站 3，配送点 25）")
    print(f"有向路径数: {len(g.edges)}，订单数: {len(planner.orders)}")
    print("邻接表示例:"); print(g.adjacency_list_text())
    for mode,label in (("distance","最短距离"),("cost","最低成本")):
        result=planner.plan_route(mode); print(f"{label}: 节点数={len(result.path)}, 距离={result.distance_km} km, 时间={result.time_min} min, 成本={result.cost_yuan} 元, 超时={len(result.late)}")
    planner.insert_order(Order("O999","D25",1,"08:00","09:00","urgent"))
    planner.graph.update_traffic("E001",1.25)
    result=planner.plan_route("distance")
    print(f"动态事件: E001 拥堵 25%，重规划={result.replanned}，紧急订单已纳入={('O999' in result.delivered)}")


class DeliveryApp:
    COLORS={"warehouse":"#d94841","transfer":"#f08c46","delivery":"#2f9e44"}
    def __init__(self, planner: LogisticsPlanner):
        self.planner=planner; self.root=tk.Tk(); self.root.title("电商物流配送路径规划系统"); self.root.geometry("1180x760")
        self.canvas=tk.Canvas(self.root,width=900,height=650,bg="#f8f9fa",highlightthickness=0); self.canvas.pack(side=tk.LEFT,fill=tk.BOTH,expand=True)
        panel=ttk.Frame(self.root,padding=10); panel.pack(side=tk.RIGHT,fill=tk.Y)
        ttk.Label(panel,text="配送路径控制",font=("Microsoft YaHei",14,"bold")).pack(anchor="w",pady=(0,8))
        ttk.Button(panel,text="按距离规划",command=lambda:self.plan("distance")).pack(fill="x",pady=3)
        ttk.Button(panel,text="按成本规划",command=lambda:self.plan("cost")).pack(fill="x",pady=3)
        ttk.Button(panel,text="插入紧急订单",command=self.insert_urgent).pack(fill="x",pady=3)
        ttk.Button(panel,text="模拟拥堵",command=self.simulate_traffic).pack(fill="x",pady=3)
        ttk.Button(panel,text="重置图数据",command=self.reset).pack(fill="x",pady=3)
        self.log=tk.Text(panel,width=36,height=28,font=("Consolas",10)); self.log.pack(pady=10)
        self.draw()

    def draw(self, route: Optional[List[str]]=None):
        self.canvas.delete("all"); route_edges=set(zip(route,route[1:])) if route else set()
        for e in self.planner.graph.edges.values():
            a=self.planner.graph.nodes[e.source]; b=self.planner.graph.nodes[e.target]
            color="#e03131" if (e.source,e.target) in route_edges else ("#f59f00" if e.status=="拥堵" else "#adb5bd")
            self.canvas.create_line(a.x,a.y,b.x,b.y,arrow=tk.LAST,fill=color,width=3 if (e.source,e.target) in route_edges else 1)
        for n in self.planner.graph.nodes.values():
            color=self.COLORS[n.type]; r=10 if n.type=="delivery" else 15
            self.canvas.create_oval(n.x-r,n.y-r,n.x+r,n.y+r,fill=color,outline="white",width=2)
            self.canvas.create_text(n.x,n.y-20,text=n.id,fill="#212529",font=("Microsoft YaHei",8))

    def log_result(self,result: RouteResult):
        self.log.insert("end",f"{result.mode}：{result.distance_km} km / {result.time_min} min / {result.cost_yuan} 元\n")
        self.log.insert("end",f"配送 {len(result.delivered)} 单，超时 {len(result.late)} 单，罚金 {result.penalty} 元\n")
        self.log.insert("end",f"重规划触发：{result.replanned}\n\n"); self.log.see("end"); self.draw(result.path)

    def plan(self,mode): self.log_result(self.planner.plan_route(mode))
    def insert_urgent(self):
        self.planner.insert_order(Order("O999","D25",1,"08:00","09:00","urgent")); self.log.insert("end","已插入紧急订单 O999 -> D25\n")
    def simulate_traffic(self):
        changed=self.planner.graph.update_traffic("E001",1.25); self.log.insert("end",f"E001 耗时增加 25%，触发重规划：{changed}\n"); self.draw()
    def reset(self): self.planner=LogisticsPlanner(load_config(DEFAULT_CONFIG)); self.log.delete("1.0","end"); self.draw()
    def run(self): self.root.mainloop()


DEFAULT_CONFIG=Path(__file__).resolve().parents[1]/"data"/"config.json"

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description="电商物流配送路径规划系统")
    parser.add_argument("--demo",action="store_true",help="运行现场演示模式")
    parser.add_argument("--config",type=Path,default=DEFAULT_CONFIG)
    args=parser.parse_args()
    if args.demo: run_demo(args.config)
    else: DeliveryApp(LogisticsPlanner(load_config(args.config))).run()
