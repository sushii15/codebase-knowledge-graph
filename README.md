# codebase-knowledge-graph

[![Python](https://img.shields.io/badge/Python-3.8%2B-blue?logo=python)](https://python.org)
[![License](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Tests](https://img.shields.io/badge/Tests-Passing-brightgreen)]()
[![No API Keys](https://img.shields.io/badge/API%20Keys-None%20Required-orange)]()

> **Understand any Python codebase in seconds.** Parses your source files with Python's built-in AST, builds a directed call graph, and ranks every function and class by architectural importance using a pure-Python PageRank implementation.

---

## Why this exists

When onboarding to a large codebase, the hardest question is: *where should I start reading?* `codebase-knowledge-graph` answers that by treating your code like a web — the most-linked nodes (functions called by many others) surface to the top, just like Google's original PageRank surfaces the most-linked pages.

---

## Features

- **Zero external dependencies** — uses only Python stdlib (`ast`, `json`, `pathlib`, `argparse`)
- **AST-level accuracy** — understands classes, methods, nested functions, async functions
- **PageRank ranking** — pure-Python implementation, no scipy/numpy needed
- **ASCII visualisation** — works in any terminal
- **JSON export** — pipe results into other tools or dashboards
- **In-/out-degree analysis** — see what calls what

---

## Installation

```bash
git clone https://github.com/sushii15/codebase-knowledge-graph.git
cd codebase-knowledge-graph
# No pip install required — stdlib only!
```

---

## Usage

```bash
# Analyse the current directory
python analyzer.py .

# Analyse a specific project, show top 20 nodes
python analyzer.py /path/to/your/project --top 20

# Export full graph as JSON
python analyzer.py /path/to/your/project --export graph.json

# Adjust PageRank damping factor (default 0.85)
python analyzer.py . --damping 0.90
```

### Example Output

```
Scanning: /home/user/myproject
Found 47 definitions (8 classes, 39 functions) with 63 call edges

╔══════════════════════════════════════════════════════════╗
║       CODEBASE KNOWLEDGE GRAPH — TOP NODES (PageRank)    ║
╠══════════════════════════════════════════════════════════╣
  Rank    Score  Bar                   Kind        Name
  ────────────────────────────────────────────────────────────
  1     0.08432  [##################]  [F] function  core.build_graph
  2     0.07215  [###############...]  [C] class     core.KnowledgeGraph
  3     0.05891  [############......]  [F] function  core.pagerank
  4     0.04723  [#########.........]  [F] function  utils.parse_file
  5     0.03801  [#######...........]  [C] class     core.CodeVisitor
╚══════════════════════════════════════════════════════════╝

Top Callers (most calls made):
   12x  core.build_graph
    8x  core.KnowledgeGraph.add_call_edge
    ...

Most Called (highest in-degree):
    9x  core.pagerank
    7x  utils.parse_file
    ...

Analysis complete.
```

---

## How it works

1. **AST Parse** — walks every `.py` file, collecting `FunctionDef`, `ClassDef`, and `Call` nodes
2. **Name Resolution** — maps short call names back to fully-qualified definitions
3. **PageRank** — runs 50 iterations of the damped random-walk algorithm on the call graph
4. **Ranking** — surfaces nodes most likely to be visited in a random code-reading walk

---

## Running Tests

```bash
python -m pytest test_analyzer.py -v
# or
python test_analyzer.py
```

---

## Contributing

1. Fork the repo
2. Create a branch: `git checkout -b feature/my-improvement`
3. Commit your changes: `git commit -m 'feat: add X'`
4. Push and open a Pull Request

All contributions welcome — especially ideas for visualisation, language support (JS/TS via tree-sitter), or IDE integrations.

---

## License

MIT License — Copyright (c) 2026 sushii15

Permission is hereby granted, free of charge, to any person obtaining a copy of this software to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software.
