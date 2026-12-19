import hashlib

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from zeikan.config import STATE
from zeikan.models import Blob, Occurrence, Source
from zeikan.storage import file_name, store, validated_type


def notify_worker():
    # No busy polling of a sleeping hosted PostgreSQL instance.
    try:
        (STATE / "jobs.wake").touch()
    except OSError:
        pass  # the consumer also performs a periodic recovery scan


def ingest(db, job, name, data, parent=None):
    name = file_name(name)
    media = validated_type(name, data)
    sha = hashlib.sha256(data).hexdigest()
    key = f"org/{job.org_id}/{sha}"
    stmt = insert(Blob).values(
        org_id=job.org_id, sha256=sha, size=len(data), object_key=key, media_type=media
    )
    blob = db.scalar(
        stmt.on_conflict_do_nothing(index_elements=["org_id", "sha256"]).returning(Blob)
    )
    if blob is None:
        blob = db.scalar(select(Blob).filter_by(org_id=job.org_id, sha256=sha))
    else:
        # The key is derived from the bytes. A retry will populate the same key
        # if the DB transaction was interrupted after a successful upload.
        store().put(key, data)
    if blob.media_type != media:
        raise ValueError("Nội dung đã lưu thuộc định dạng khác.")
    file = db.scalar(select(Source).filter_by(job_id=job.id, blob_id=blob.id))
    duplicate = file is not None
    if file is None:
        file = Source(
            org_id=job.org_id,
            job_id=job.id,
            blob_id=blob.id,
            filename=name,
            depth=0 if parent is None else parent.depth + 1,
        )
        db.add(file)
        db.flush()
    if parent and file.id == parent.id:
        raise ValueError("Tệp đính kèm tự tham chiếu.")
    occ = Occurrence(
        job_id=job.id, file_id=file.id, parent_file_id=parent.id if parent else None, filename=name
    )
    db.add(occ)
    db.flush()
    return dict(
        file_id=str(file.id),
        receipt_id=str(occ.id),
        filename=name,
        duplicate=duplicate,
        state=file.state,
    )
