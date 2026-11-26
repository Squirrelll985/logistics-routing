import json, math
from pathlib import Path

out = Path(__file__).resolve().parents[1] / "data" / "config.json"
nodes = []
nodes += [
    {"id":"W01","name":"一号仓库","type":"warehouse","x":60,"y":320},
    {"id":"W02","name":"二号仓库","type":"warehouse","x":840,"y":320},
]
for i,(x,y) in enumerate([(210,120),(450,80),(690,120)],1):
    nodes.append({"id":f"T{i:02d}","name":f"中转站{i}","type":"transfer","x":x,"y":y})
for i in range(25):
    row,col=divmod(i,5)
    nodes.append({"id":f"D{i+1:02d}","name":f"配送点{i+1:02d}","type":"delivery","x":120+col*150,"y":220+row*75})

# 将节点按固定顺序连成双向环，再添加跳跃边，生成有向边。
order = [n["id"] for n in nodes]
edge_pairs=[]
def add_pair(a,b):
    if (a,b) not in edge_pairs: edge_pairs.append((a,b))
    if (b,a) not in edge_pairs: edge_pairs.append((b,a))
for i,a in enumerate(order): add_pair(a, order[(i+1)%len(order)])
for gap in (3,5):
    for i,a in enumerate(order): add_pair(a, order[(i+gap)%len(order)])
lookup={n["id"]:n for n in nodes}
edges=[]
for idx,(a,b) in enumerate(edge_pairs,1):
    na,nb=lookup[a],lookup[b]
    d=round(math.hypot(na["x"]-nb["x"], na["y"]-nb["y"])/35,2)
    d=max(d,1.0)
    edges.append({"id":f"E{idx:03d}","from":a,"to":b,"distance_km":d,"time_min":round(d*2.2+4,1),"cost_yuan":round(d*2.6+3,1),"status":"畅通"})
orders=[]
windows=[("09:00","11:00"),("10:00","12:00"),("13:00","15:00"),("14:00","16:00")]
for i in range(25):
    start,end=windows[i%len(windows)]
    orders.append({"id":f"O{i+1:03d}","destination":f"D{i+1:02d}","quantity":1+(i%4),"window_start":start,"window_end":end,"priority":"normal"})
config={"project":"物流配送系统","version":"1.0","vehicle":{"id":"V01","capacity":80,"start_warehouse":"W01","start_time":"08:00"},"nodes":nodes,"edges":edges,"orders":orders}
out.write_text(json.dumps(config,ensure_ascii=False,indent=2),encoding="utf-8")
print(f"nodes={len(nodes)} edges={len(edges)} orders={len(orders)}")
