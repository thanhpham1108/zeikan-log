"""Validate an isolated research snapshot before replace. Never moves the release pointer."""

from dataset_io import checksum_tree
from normalization.coverage import export_snapshot
from normalization.registry import P1_SOURCE
from normalization.structure import catalog, struct_path
from mapping.hs import PHASE2A
from validation.integrity import integrity
from regbase import *
import shutil


def build_key(sources, work, at, version):
    parts = [
        (p.relative_to(BASE).as_posix(), filehash(p))
        for folder in ["normalization", "mapping", "config", "parsers"]
        for p in sorted((BASE / folder).glob("*"))
        if p.is_file()
    ]
    for name in ["regbase.py", "schema.py", "dataset_io.py"]:
        parts.append((name, filehash(BASE / name)))
    for p in [PHASE2A, P1_SOURCE, work / "SOURCE_REGISTRY.json", work / "logs/sync.jsonl"]:
        parts.append((p.name, filehash(p) if p.exists() else None))
    return digest(
        jsonstr(
            [
                at,
                version,
                parts,
                [
                    (x["number"], x["snapshot"], x["page"]["checked_at"], struct_path(x, work).name)
                    for x in sources
                ],
            ]
        )
    )


def restore_interrupted(work, out):
    journal = work / "checkpoints" / ("refresh-" + digest(str(out))[:20] + ".json")
    if not journal.exists():
        return journal
    state = read(journal)
    old = Path(state["old"])
    if (
        not out.exists()
        and old.exists()
        and old.parent == work / "archives"
        and (old / "manifest.json").is_file()
    ):
        old.rename(out)
    if not out.is_dir():
        raise ValueError("Inspect local refresh journal and archive before continuing.")
    journal.unlink()
    return journal


def export(out=OUT, work=WORK, *, at=CUTOFF, version=VERSION, force=False, allow_incomplete=False):
    out = Path(out).resolve()
    work = Path(work).resolve()
    if (
        out in [BASE, work, HS, P1]
        or out in work.parents
        or BASE in out.parents
        or HS in out.parents
        or P1 in out.parents
    ):
        raise ValueError("Unsafe target")
    at = date.fromisoformat(at).isoformat()
    if not re.fullmatch(r"[\w.\-]{1,72}", version):
        raise ValueError("Invalid version")
    if at > today():
        raise ValueError("Research cutoff must not be in the future")
    journal = restore_interrupted(work, out)
    docs = catalog(work)
    missing = sorted({x["number"] for x in read(CFG / "documents.json")} - {x["number"] for x in docs})
    if not docs or (missing and not allow_incomplete):
        raise ValueError(f"Missing source files ({len(missing)}). Run sync first.")
    from parsers.grid import SIGNED_COPY, profile

    if any(a["sha256"] == SIGNED_COPY for d in docs for a in d["assets"]) and not profile(work):
        raise ValueError("Public table review incomplete. Recreate locked grid before exporting.")
    key_ = build_key(docs, work, at, version)
    prior = read(out / "manifest.json", {})
    if out.exists() and any(out.iterdir()):
        if (
            prior.get("verification_status") != "STAGING_RESEARCH_ONLY"
            or not prior.get("files")
            or checksum_tree(out) != prior["files"]
        ):
            raise ValueError("Destination is not an intact research dataset. Use a separate REG_OUT.")
        if not force and key_ == prior.get("input_fingerprint"):
            return dict(
                state="REUSED", path=str(out), version=version, validation=integrity(out, raw=work / "raw")
            )
    out.parent.mkdir(parents=True, exist_ok=True)
    stage = work / "interim" / "exports"
    stage.mkdir(parents=True, exist_ok=True)
    if stage.stat().st_dev != out.parent.stat().st_dev:
        raise ValueError("REG_WORK and REG_OUT must share a filesystem for rename")
    tmp = Path(tempfile.mkdtemp(dir=stage, prefix="candidate-"))
    try:
        manifest = export_snapshot(tmp, at, work, docs, version)
        manifest["input_fingerprint"] = key_
        manifest["missing_configured_documents"] = missing
        write(tmp / "manifest.json", manifest)
        checked = integrity(tmp, raw=work / "raw")
        archive = None
        if out.exists() and prior:
            archive = work / "archives" / (filehash(out / "manifest.json") + "-" + uid("SAVE", now()))
            archive.parent.mkdir(parents=True, exist_ok=True)
            write(journal, dict(old=str(archive), new=str(tmp), target=str(out)))
            out.rename(archive)
        try:
            tmp.rename(out)
        except BaseException:
            if archive and not out.exists():
                archive.rename(out)
            raise
        journal.unlink(missing_ok=True)
        return dict(
            state="EXPORTED",
            path=str(out),
            version=version,
            content=filehash(out / "manifest.json"),
            archive=str(archive) if archive else None,
            seconds=manifest["build_seconds"],
            validation=checked,
        )
    except BaseException:
        log(work / "logs/export_failures.jsonl", dict(at=now(), candidate=str(tmp), reg_out=str(out)))
        raise
