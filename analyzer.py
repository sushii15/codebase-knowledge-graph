#!/usr/bin/env python3
"""
codebase-knowledge-graph: Static analysis tool that builds a knowledge graph
from Python codebases, runs PageRank to identify critical code, and visualizes
the dependency structure.
"""

import ast
import os
import sys
import json
import argparse
from pathlib import Path
from collections import defaultdict
from typing import Dict, List, Set, Tuple, Optional


# ─── AST Visitor ────────────────────────────────────────────────────────────

class CodeVisitor(ast.NodeVisitor):
    """Extract definitions and relationships from a Python AST."""

    def __init__(self, module_name: str):
        self.module = module_name
        self.definitions: List[dict] = []
        self.calls: List[Tuple[str, str]] = []
        self.imports: List[Tuple[str, str]] = []
        self._scope_stack: List[str] = [module_name]

    def _current_scope(self) -> str:
        return ".".join(self._scope_stack)

    def visit_ClassDef(self, node: ast.ClassDef):
        fqn = f"{self._current_scope()}.{node.name}"
        self.definitions.append({"fqn": fqn, "kind": "class", "lineno": node.lineno, "module": self.module})
        self._scope_stack.append(node.name)
        self.generic_visit(node)
        self._scope_stack.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef):
        self._visit_funcdef(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
        self._visit_funcdef(node)

    def _visit_funcdef(self, node):
        fqn = f"{self._current_scope()}.{node.name}"
        self.definitions.append({"fqn": fqn, "kind": "function", "lineno": node.lineno, "module": self.module})
        self._scope_stack.append(node.name)
        self.generic_visit(node)
        self._scope_stack.pop()

    def visit_Call(self, node: ast.Call):
        caller = self._current_scope()
        callee = self._resolve_call(node.func)
        if callee:
            self.calls.append((caller, callee))
        self.generic_visit(node)

    def _resolve_call(self, func_node) -> Optional[str]:
        if isinstance(func_node, ast.Name):
            return func_node.id
        if isinstance(func_node, ast.Attribute):
            return func_node.attr
        return None

    def visit_Import(self, node: ast.Import):
        for alias in node.names:
            self.imports.append((alias.name, alias.asname or alias.name))

    def visit_ImportFrom(self, node: ast.ImportFrom):
        module = node.module or ""
        for alias in node.names:
            self.imports.append((f"{module}.{alias.name}", alias.asname or alias.name))


# ─── Graph ────────────────────────────────────────────────────────────────────

class KnowledgeGraph:
    def __init__(self):
        self.nodes: Dict[str, dict] = {}
        self.edges: List[Tuple[str, str]] = []
        self._name_index: Dict[str, List[str]] = defaultdict(list)

    def add_node(self, meta: dict):
        fqn = meta["fqn"]
        self.nodes[fqn] = meta
        short = fqn.split(".")[-1]
        self._name_index[short].append(fqn)

    def add_call_edge(self, caller_fqn: str, callee_name: str):
        candidates = self._name_index.get(callee_name, [])
        for dst in candidates:
            if dst != caller_fqn:
                self.edges.append((caller_fqn, dst))
                return

    def pagerank(self, damping: float = 0.85, iterations: int = 50) -> Dict[str, float]:
        n = len(self.nodes)
        if n == 0:
            return {}
        fqns = list(self.nodes.keys())
        idx = {fqn: i for i, fqn in enumerate(fqns)}
        scores = [1.0 / n] * n
        in_links: List[List[int]] = [[] for _ in range(n)]
        out_count = [0] * n
        for src, dst in self.edges:
            if src in idx and dst in idx:
                s, d = idx[src], idx[dst]
                in_links[d].append(s)
                out_count[s] += 1
        for _ in range(iterations):
            new_scores = [(1 - damping) / n] * n
            for i in range(n):
                for j in in_links[i]:
                    if out_count[j] > 0:
                        new_scores[i] += damping * scores[j] / out_count[j]
            scores = new_scores
        return {fqns[i]: scores[i] for i in range(n)}

    def summary(self) -> dict:
        return {
            "total_nodes": len(self.nodes),
            "total_edges": len(self.edges),
            "classes": sum(1 for n in self.nodes.values() if n["kind"] == "class"),
            "functions": sum(1 for n in self.nodes.values() if n["kind"] == "function"),
        }


# ─── Builder ──────────────────────────────────────────────────────────────────

def parse_file(path: Path, root: Path) -> Optional[CodeVisitor]:
    rel = path.relative_to(root)
    module_name = ".".join(rel.with_suffix("").parts)
    try:
        source = path.read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(source, filename=str(path))
    except SyntaxError:
        return None
    visitor = CodeVisitor(module_name)
    visitor.visit(tree)
    return visitor


def build_graph(root: Path) -> KnowledgeGraph:
    g = KnowledgeGraph()
    visitors: List[CodeVisitor] = []
    for py_file in root.rglob("*.py"):
        v = parse_file(py_file, root)
        if v:
            visitors.append(v)
            for defn in v.definitions:
                g.add_node(defn)
    for v in visitors:
        for caller_fqn, callee_name in v.calls:
            if caller_fqn in g.nodes:
                g.add_call_edge(caller_fqn, callee_name)
    return g


# ─── Display ──────────────────────────────────────────────────────────────────

def print_ascii_tree(graph: KnowledgeGraph, scores: Dict[str, float], top_n: int = 20):
    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:top_n]
    max_score = ranked[0][1] if ranked else 1
    print("\n╔══════════════════════════════════════════════════════════╗")
    print("║       CODEBASE KNOWLEDGE GRAPH — TOP NODES (PageRank)    ║")
    print("╠══════════════════════════════════════════════════════════╣")
    print(f"  {'Rank':<5} {'Score':>8}  {'Bar':<20}  {'Kind':<10}  Name")
    print("  " + "─" * 60)
    for rank, (fqn, score) in enumerate(ranked, 1):
        kind = graph.nodes[fqn]["kind"]
        bar_len = int((score / max_score) * 18)
        bar = "#" * bar_len + "." * (18 - bar_len)
        short_name = fqn if len(fqn) <= 35 else "..." + fqn[-32:]
        icon = "[C]" if kind == "class" else "[F]"
        print(f"  {rank:<5} {score:>8.5f}  [{bar}]  {icon} {kind:<8}  {short_name}")
    print("╚══════════════════════════════════════════════════════════╝")


def print_edge_summary(graph: KnowledgeGraph):
    out_degree: Dict[str, int] = defaultdict(int)
    in_degree: Dict[str, int] = defaultdict(int)
    for src, dst in graph.edges:
        out_degree[src] += 1
        in_degree[dst] += 1
    print("\nTop Callers (most calls made):")
    for fqn, cnt in sorted(out_degree.items(), key=lambda x: x[1], reverse=True)[:5]:
        print(f"  {cnt:>4}x  {fqn}")
    print("\nMost Called (highest in-degree):")
    for fqn, cnt in sorted(in_degree.items(), key=lambda x: x[1], reverse=True)[:5]:
        print(f"  {cnt:>4}x  {fqn}")


def export_json(graph: KnowledgeGraph, scores: Dict[str, float], out_path: Path):
    data = {
        "summary": graph.summary(),
        "nodes": [{**meta, "pagerank": scores.get(fqn, 0)} for fqn, meta in graph.nodes.items()],
        "edges": [{"src": s, "dst": d} for s, d in graph.edges],
    }
    out_path.write_text(json.dumps(data, indent=2))
    print(f"\nJSON exported -> {out_path}")


# ─── CLI ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Build a knowledge graph of a Python codebase using AST + PageRank"
    )
    parser.add_argument("root", nargs="?", default=".", help="Root directory to analyse")
    parser.add_argument("--top", type=int, default=15, help="Top N nodes to show")
    parser.add_argument("--export", metavar="FILE", help="Export graph as JSON")
    parser.add_argument("--damping", type=float, default=0.85, help="PageRank damping factor")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"Error: {root} is not a directory", file=sys.stderr)
        sys.exit(1)

    print(f"\nScanning: {root}")
    graph = build_graph(root)
    summary = graph.summary()
    print(f"Found {summary['total_nodes']} definitions "
          f"({summary['classes']} classes, {summary['functions']} functions) "
          f"with {summary['total_edges']} call edges")

    if not graph.nodes:
        print("No Python definitions found.")
        sys.exit(0)

    scores = graph.pagerank(damping=args.damping)
    print_ascii_tree(graph, scores, top_n=args.top)
    print_edge_summary(graph)

    if args.export:
        export_json(graph, scores, Path(args.export))

    print("\nAnalysis complete.\n")


if __name__ == "__main__":
    main()
