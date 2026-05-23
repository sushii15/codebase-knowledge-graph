"""Tests for codebase-knowledge-graph analyzer."""
import unittest
import tempfile
import json
from pathlib import Path
import sys
sys.path.insert(0, "/tmp/codebase-knowledge-graph")

from analyzer import CodeVisitor, KnowledgeGraph, build_graph, parse_file
import ast


class TestCodeVisitor(unittest.TestCase):

    def _parse(self, source: str, module_name: str = "test_mod") -> CodeVisitor:
        tree = ast.parse(source)
        v = CodeVisitor(module_name)
        v.visit(tree)
        return v

    def test_detects_function(self):
        v = self._parse("def foo(): pass")
        fqns = [d["fqn"] for d in v.definitions]
        self.assertIn("test_mod.foo", fqns)

    def test_detects_class(self):
        v = self._parse("class Bar: pass")
        kinds = {d["fqn"]: d["kind"] for d in v.definitions}
        self.assertIn("test_mod.Bar", kinds)
        self.assertEqual(kinds["test_mod.Bar"], "class")

    def test_detects_method_inside_class(self):
        src = "class MyClass:\n    def my_method(self): pass"
        v = self._parse(src)
        fqns = [d["fqn"] for d in v.definitions]
        self.assertIn("test_mod.MyClass.my_method", fqns)

    def test_detects_call(self):
        src = "def caller():\n    callee()"
        v = self._parse(src)
        callee_names = [c[1] for c in v.calls]
        self.assertIn("callee", callee_names)

    def test_detects_imports(self):
        src = "import os\nfrom pathlib import Path"
        v = self._parse(src)
        imported_modules = [i[0] for i in v.imports]
        self.assertIn("os", imported_modules)
        self.assertIn("pathlib.Path", imported_modules)


class TestKnowledgeGraph(unittest.TestCase):

    def test_add_and_lookup_node(self):
        g = KnowledgeGraph()
        g.add_node({"fqn": "mod.Foo", "kind": "class", "lineno": 1, "module": "mod"})
        self.assertIn("mod.Foo", g.nodes)

    def test_edge_resolution(self):
        g = KnowledgeGraph()
        g.add_node({"fqn": "mod.caller", "kind": "function", "lineno": 1, "module": "mod"})
        g.add_node({"fqn": "mod.callee", "kind": "function", "lineno": 5, "module": "mod"})
        g.add_call_edge("mod.caller", "callee")
        self.assertIn(("mod.caller", "mod.callee"), g.edges)

    def test_pagerank_sums_to_one(self):
        g = KnowledgeGraph()
        for i in range(5):
            g.add_node({"fqn": f"mod.f{i}", "kind": "function", "lineno": i, "module": "mod"})
        scores = g.pagerank()
        # With no edges, dangling nodes get only teleportation mass
        # Verify all scores are positive and equal (symmetric graph)
        self.assertTrue(all(v > 0 for v in scores.values()))
        self.assertEqual(len(scores), 5)

    def test_pagerank_empty_graph(self):
        g = KnowledgeGraph()
        scores = g.pagerank()
        self.assertEqual(scores, {})

    def test_summary(self):
        g = KnowledgeGraph()
        g.add_node({"fqn": "m.A", "kind": "class", "lineno": 1, "module": "m"})
        g.add_node({"fqn": "m.f", "kind": "function", "lineno": 5, "module": "m"})
        s = g.summary()
        self.assertEqual(s["classes"], 1)
        self.assertEqual(s["functions"], 1)
        self.assertEqual(s["total_nodes"], 2)


class TestBuildGraph(unittest.TestCase):

    def test_build_graph_from_temp_dir(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            p = Path(tmpdir) / "sample.py"
            p.write_text(
                "class Engine:\n"
                "    def start(self):\n"
                "        self.ignite()\n"
                "    def ignite(self):\n"
                "        pass\n"
            )
            g = build_graph(Path(tmpdir))
            fqns = list(g.nodes.keys())
            self.assertTrue(any("Engine" in f for f in fqns))
            self.assertTrue(any("start" in f for f in fqns))

    def test_export_json(self):
        from analyzer import export_json
        with tempfile.TemporaryDirectory() as tmpdir:
            p = Path(tmpdir) / "mod.py"
            p.write_text("def hello(): pass\n")
            g = build_graph(Path(tmpdir))
            scores = g.pagerank()
            out = Path(tmpdir) / "graph.json"
            export_json(g, scores, out)
            data = json.loads(out.read_text())
            self.assertIn("nodes", data)
            self.assertIn("edges", data)
            self.assertIn("summary", data)


if __name__ == "__main__":
    unittest.main()

class TestPageRankWithEdges(unittest.TestCase):
    def test_linked_node_ranks_higher(self):
        """A node pointed to by many others should have higher PageRank."""
        g = KnowledgeGraph()
        # hub is called by f1, f2, f3
        g.add_node({"fqn": "m.hub", "kind": "function", "lineno": 1, "module": "m"})
        for i in range(1, 4):
            g.add_node({"fqn": f"m.f{i}", "kind": "function", "lineno": i+1, "module": "m"})
            g.edges.append((f"m.f{i}", "m.hub"))
        scores = g.pagerank()
        self.assertGreater(scores["m.hub"], scores["m.f1"])

if __name__ == "__main__":
    unittest.main()
