"""Render portable Markdown guides from catalog.json (standard library only)."""

import argparse
import json
from pathlib import Path


GUIDES_ROOT = Path(__file__).resolve().parents[1] / "src/scpy_installer/assets/workflow_guides"


def render(root=GUIDES_ROOT):
    catalog = json.loads((root / "catalog.json").read_text(encoding="utf-8"))
    (root / "guides").mkdir(exist_ok=True)
    index = [
        "# SpectroChemPy workflows",
        "",
        catalog["notice"],
        "",
        "Read [the shared guidance](COMMON.md) before starting.",
        "",
    ]
    for domain in catalog["domains"]:
        index += [f"## {domain['title']}", "", "| Workflow | Goal |", "|---|---|"]
        for guide in catalog["guides"]:
            if guide["domain"] != domain["id"]:
                continue
            index.append(f"| [{guide['title']}]({guide['path']}) | {guide['goal']} |")
            lines = [
                f"# {guide['title']}",
                "",
                guide["goal"],
                "",
                "Status: prepared against sources; workspace execution still needs verification.",
                "",
                "## Before starting",
                "",
            ]
            lines += [f"- {item}" for item in guide["prerequisites"]]
            lines += [
                "",
                "Also read [the shared guidance](../COMMON.md).",
                "",
                "## Questions to clarify",
                "",
            ]
            lines += [f"- {item}" for item in guide["questions"]]
            lines += ["", "## Variants", ""]
            lines += [f"- **{v['title']}** — {v['condition']}" for v in guide["variants"]]
            lines += ["", "## Steps", ""]
            lines += [f"{i}. {item}" for i, item in enumerate(guide["steps"], 1)]
            lines += ["", "## Checks and limitations", ""]
            lines += [f"- {item}" for item in guide["checks"]]
            lines += [
                "",
                "## Ready-to-use agent request",
                "",
                "```text",
                guide["prompt"],
                "```",
                "",
                "## Documentation and examples",
                "",
            ]
            for ref in guide["references"]:
                lines += [
                    f"- [{ref['title']}]({ref['url']}) — {ref['role']}.",
                    f"  [Pinned source]({ref['source_url']}).",
                ]
                if ref["online_check"].startswith("web_tool_could_not_open"):
                    lines.append(
                        "  Online page could not be opened during preparation; use the pinned source."
                    )
                elif ref["online_check"] == "not_checked_online":
                    lines.append("  Deployed page not checked during preparation.")
            lines += [
                "",
                "The `latest` pages evolve. Compare their API with the installed version;",
                "pinned sources preserve provenance without guaranteeing compatibility.",
                "",
            ]
            (root / guide["path"]).write_text("\n".join(lines), encoding="utf-8")
        index.append("")
    (root / "INDEX.md").write_text("\n".join(index), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=GUIDES_ROOT)
    render(parser.parse_args().root)
