"""Check catalogue structure, generated content, and optional source hashes."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

from render_guides import GUIDES_ROOT, render


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=GUIDES_ROOT)
    parser.add_argument("--core-root", type=Path)
    parser.add_argument("--nmr-root", type=Path)
    args = parser.parse_args()
    root = args.root
    catalog = json.loads((root / "catalog.json").read_text(encoding="utf-8"))
    manifest = json.loads((root / "SOURCE_MANIFEST.json").read_text(encoding="utf-8"))
    assert catalog["schema_version"] == "1.0"
    assert catalog["language"] == catalog["default_output_language"] == "en"
    assert (root / catalog["common_policy"]).is_file()
    domains = {d["id"]: d for d in catalog["domains"]}
    ids, paths, references = set(), set(), set()
    counts = dict.fromkeys(domains, 0)
    for guide in catalog["guides"]:
        assert re.fullmatch(r"[a-z][a-z0-9-]+", guide["id"])
        assert guide["id"] not in ids
        ids.add(guide["id"])
        assert guide["domain"] in domains
        counts[guide["domain"]] += 1
        path = Path(guide["path"])
        assert not path.is_absolute() and ".." not in path.parts
        assert path.as_posix() == f"guides/{guide['id']}.md"
        assert guide["path"] not in paths
        paths.add(guide["path"])
        assert (root / path).is_file()
        assert guide["status"] == "source_checked"
        assert guide["execution_status"] == "not_run"
        assert (
            guide["requirements"]["plugin_distribution"]
            == domains[guide["domain"]]["plugin_distribution"]
        )
        for field in ("title", "goal", "prompt"):
            assert isinstance(guide[field], str) and guide[field].strip()
        assert "Use English unless I request another language" in guide["prompt"]
        for field in (
            "prerequisites",
            "questions",
            "variants",
            "steps",
            "checks",
            "references",
        ):
            assert isinstance(guide[field], list) and guide[field]
        for variant in guide["variants"]:
            assert variant["title"].strip() and variant["condition"].strip()
        for ref in guide["references"]:
            assert ref["url"].startswith("https://www.spectrochempy.fr/")
            assert ref["online_check"]
            source = manifest["sources"][ref["source_key"]]
            assert f"/blob/{source['revision']}/{source['path']}" in ref["source_url"]
            references.add(ref["source_key"])
    assert set(manifest["sources"]) == references
    assert set(p.relative_to(root).as_posix() for p in (root / "guides").glob("*.md")) == paths
    with tempfile.TemporaryDirectory(prefix="catalog-check-") as temporary:
        scratch = Path(temporary)
        (scratch / "guides").mkdir()
        (scratch / "catalog.json").write_bytes((root / "catalog.json").read_bytes())
        render(scratch)
        for path in ["INDEX.md", *sorted(paths)]:
            assert (root / path).read_bytes() == (scratch / path).read_bytes(), path
    verified = []
    for key, source in manifest["sources"].items():
        checkout = {"core": args.core_root, "nmr": args.nmr_root}[source["repository"]]
        if checkout is None:
            continue
        pinned = subprocess.check_output(
            [
                "git",
                "-C",
                str(checkout),
                "show",
                f"{source['revision']}:{source['path']}",
            ]
        )
        assert hashlib.sha256(pinned).hexdigest() == source["sha256"], key
        verified.append(key)
    print(
        json.dumps(
            {
                "package_check": "passed",
                "guides": len(ids),
                "collections": counts,
                "source_files": len(references),
                "source_hashes_and_pinned_contents_verified": len(verified),
                "scientific_workflow_execution": "not_run",
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
