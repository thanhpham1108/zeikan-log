"""Version-bound build. Use a separate directory for a new release."""

from common import *
import argparse


def guard():
    p = META / "version_manifest.json"
    if p.exists():
        old = read(p)
        if (
            old["nomenclature"] != VER
            or old["dataset_release"] != RELEASE
            or old["as_of"] != ASOF
            or old["effective_from"] != FROM.isoformat()
        ):
            raise ValueError("Use a fresh build directory for another version")
        if old["source_versions"] != {
            r["id"]: dict(version=r["version"], sha256=r["sha256"]) for r in sources()
        }:
            raise ValueError("Changed input manifest. Use a fresh build directory.")
        for k, h in old["outputs"].items():
            if Path(k).is_file() and sha(k) != h:
                raise ValueError("Untracked change to " + k)
        return old["outputs"]
    if any(OUT.glob("*.parquet")):
        raise ValueError("Existing unversioned outputs, use an empty directory")
    return {}


def main():
    if not __debug__:
        raise RuntimeError("Assertions required")
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--all", required=True, action="store_true")
    ap.add_argument("--offline", action="store_true")
    args = ap.parse_args()
    old = guard()
    run(args.offline)
    for name in [
        "inspect_sources",
        "extract",
        "normalize",
        "build_hierarchy",
        "enrich_descriptions",
        "references",
        "export",
        "validate_dataset",
        "retrieval",
        "workbooks",
        "package_data",
    ]:
        print(name, flush=True)
        subprocess.run([sys.executable, str(ROOT / "scripts" / (name + ".py"))], check=True)
        if name == "export" and old:
            for k, h in old.items():
                if sha(k) != h:
                    raise ValueError("Output drift. Keep original manifest and investigate " + k)
    print("Run python -m pytest -q to test data cards, scope, versions and exports.")


if __name__ == "__main__":
    main()
