import json, unittest
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"src"))
from 物流配送路径规划系统 import LogisticsPlanner, Order, load_config

CONFIG=Path(__file__).resolve().parents[1]/"data"/"config.json"

class LogisticsTest(unittest.TestCase):
    def setUp(self): self.planner=LogisticsPlanner(load_config(CONFIG))
    def test_network_scale(self):
        self.assertGreaterEqual(len(self.planner.graph.nodes),30)
        self.assertGreaterEqual(len(self.planner.graph.edges),50)
        self.assertEqual(len([n for n in self.planner.graph.nodes.values() if n.type=="warehouse"]),2)
        self.assertEqual(len([n for n in self.planner.graph.nodes.values() if n.type=="transfer"]),3)
    def test_dijkstra_modes(self):
        p1,w1=self.planner.graph.shortest_path("W01","D01","distance")
        p2,w2=self.planner.graph.shortest_path("W01","D01","cost")
        self.assertTrue(p1 and p2); self.assertGreater(w1,0); self.assertGreater(w2,0)
    def test_route_planning(self):
        result=self.planner.plan_route("distance")
        self.assertEqual(len(result.delivered),len(self.planner.orders))
        self.assertEqual(result.path[0],"W01"); self.assertEqual(result.path[-1],"W01")
    def test_dynamic_order_and_traffic(self):
        self.planner.insert_order(Order("O999","D25",1,"08:00","09:00","urgent"))
        self.assertTrue(self.planner.graph.update_traffic("E001",1.25))
        result=self.planner.plan_route("distance")
        self.assertIn("O999",result.delivered); self.assertTrue(result.replanned)
    def test_invalid_edge(self):
        with self.assertRaises(KeyError): self.planner.graph.update_traffic("NOPE",1.2)

if __name__=="__main__": unittest.main()
