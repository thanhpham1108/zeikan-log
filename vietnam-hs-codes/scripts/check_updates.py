"""One-shot local integrity check or explicit remote byte comparison."""

from download_sources import *
import argparse


def check(online=False):
    for x in read(META / "source_manifest.json"):
        entry = {"id": x["id"], "expected": x["sha256"]}
        try:
            if online:
                with tempfile.TemporaryDirectory() as folder:
                    tmp = Path(folder) / "new"
                    fetch(x["url"], tmp)
                    digest = sha(tmp)
                    if digest != x["sha256"]:
                        dest = Path("data/pending") / x["id"] / digest / Path(x["path"]).name
                        dest.parent.mkdir(exist_ok=True, parents=True)
                        if not dest.exists():
                            dest.write_bytes(tmp.read_bytes())
                        entry["quarantined"] = str(dest)
            else:
                digest = sha(x["path"])
            entry.update(actual=digest, state="unchanged" if digest == x["sha256"] else "changed")
        except (OSError, subprocess.CalledProcessError) as e:
            entry.update(state="error", message=str(e))
        yield entry


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--online", action="store_true")
    results = list(check(parser.parse_args().online))
    print(json.dumps(results, indent=2))
    sys.exit(1 if any(x["state"] != "unchanged" for x in results) else 0)
