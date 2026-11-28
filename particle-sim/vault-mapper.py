"""
vault-mapper.py

Scans an Obsidian vault and produces a graph JSON for the particle simulator.

Output schema:
{
  "nodes": [
    {"id": "Marketing/Marketing", "path": "Marketing/Marketing.md", "folder": "Marketing", "links": 5}
  ],
  "links": [
    {"source": "00-MOC-Index", "target": "Marketing/Marketing"}
  ]
}
"""

from __future__ import annotations

import json
import os
import re
from collections import defaultdict
from pathlib import Path

WIKILINK_RE = re.compile(r"\[\[([^\]|]+)(?:\|[^\]]*)?\]\]")
VAULT_ROOT = Path(r"C:\Users\user\Documents\ObsidianVault")
OUTPUT_PATH = Path(r"C:\Users\user\agent-stack\particle-sim\vault-graph.json")


def scan_vault(root: Path) -> tuple[list[dict], list[dict]]:
    if not root.exists():
        raise FileNotFoundError(f"Vault not found: {root}")

    nodes: list[dict] = []
    links: list[dict] = []
    link_counts: dict[str, int] = defaultdict(int)
    folder_colors: dict[str, int] = {}
    color_index = 0

    md_files = sorted(root.rglob("*.md"))
    total = len(md_files)
    print(f"Scanning {total} markdown files in {root}")

    for path in md_files:
        rel = path.relative_to(root)
        folder = str(rel.parent) if rel.parent != Path(".") else "root"
        stem = str(rel.with_suffix(""))

        # Assign folder color
        if folder not in folder_colors:
            folder_colors[folder] = color_index
            color_index += 1

        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            text = ""

        targets = {m.group(1).strip() for m in WIKILINK_RE.finditer(text)}
        link_counts[stem] = len(targets)

        nodes.append({
            "id": stem,
            "path": str(rel),
            "folder": folder,
            "links": len(targets),
        })

        for target in targets:
            # Normalize target to a candidate vault path
            candidate = target
            if candidate.endswith(".md"):
                candidate = candidate[:-3]
            links.append({"source": stem, "target": candidate})

    print(f"Found {len(nodes)} nodes, {len(links)} link references")
    return nodes, links


def build_graph_json(root: Path, output: Path) -> dict:
    nodes, links = scan_vault(root)

    # Keep only links where both ends exist in the vault
    node_ids = {n["id"] for n in nodes}
    valid_links = [l for l in links if l["source"] in node_ids and l["target"] in node_ids]

    data = {
        "vault": str(root),
        "nodeCount": len(nodes),
        "linkCount": len(valid_links),
        "nodes": nodes,
        "links": valid_links,
    }

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(data, ensure_ascii=True, indent=2), encoding="utf-8")
    print(f"Wrote graph to {output}")
    return data


if __name__ == "__main__":
    build_graph_json(VAULT_ROOT, OUTPUT_PATH)
