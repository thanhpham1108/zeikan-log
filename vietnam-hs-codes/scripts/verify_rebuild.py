"""Compare complete canonical outputs with a separate build without sharing caches."""

from common import *
import argparse


def verify(folder):
    if folder.resolve() == ROOT:
        raise ValueError("Select an independent build directory")
    outputs = read(META / "version_manifest.json")["outputs"]
    files = list(outputs) + [
        "metadata/version_manifest.json",
        "metadata/schema.json",
        "reports/validation_results.json",
        "huggingface_release/data/sources.parquet",
        "reports/retrieval_readiness.md",
        "reports/synthetic_queries.json",
        "reports/self_retrieval.csv",
    ]
    details = []
    for k in files:
        same = sha(k) == sha(folder / k) and (k not in outputs or sha(k) == outputs[k])
        details.append(dict(file=k, match=same))
    if not all(r["match"] for r in details):
        raise ValueError([r for r in details if not r["match"]])
    write(REP / "rebuild_check.json", details)
    print(len(details), "matching SHA-256 hashes")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder", type=Path)
    verify(ap.parse_args().folder)
