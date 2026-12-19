"""Local extraction for customs documents with cell, page and email lineage."""

from ._mapping import classify, document, document_identifier
from ._sources import EMPTY_WARNING, ExtractionError, read

__all__ = ["extract"]


def extract(filename: str, data: bytes) -> dict:
    """Read one file and return documents, enclosed attachments and safe warnings.

    Attachments retain their bytes for the caller to handle independently. Sources
    are never executed, and the extractor makes no remote requests.
    """
    notices: list[str] = []
    try:
        sources, attachments = read(filename, data, notices)
        if not sources and not attachments:
            notices.append(EMPTY_WARNING)
        if sources and not any(source.rows for source in sources):
            notices.append(EMPTY_WARNING)
        documents = []
        if sources and sources[0].locator.startswith("page:"):
            groups = []
            for source in sources:
                classification = classify(source)
                kind = classification.kind
                identifier = document_identifier(source, kind)
                if not groups:
                    groups.append((classification, identifier, [source]))
                    continue
                previous, previous_identifier, group = groups[-1]
                changed_kind = previous.kind not in {"UNKNOWN", kind}
                changed_identifier = (
                    kind == previous.kind
                    and identifier is not None
                    and previous_identifier is not None
                    and identifier != previous_identifier
                )
                if changed_identifier or (classification.titled and changed_kind):
                    groups.append((classification, identifier, [source]))
                    continue
                group.append(source)
                if previous.kind == "UNKNOWN" and kind != "UNKNOWN":
                    groups[-1] = classification, identifier, group
                elif (
                    previous.kind == kind and previous_identifier is None and identifier is not None
                ):
                    groups[-1] = classification, identifier, group
            for classification, _, group in groups:
                location = (
                    group[0].locator
                    if len(group) == 1
                    else f"{group[0].locator}–{group[-1].locator}"
                )
                documents.append(document(group, classification, location, notices))
        else:
            for source in sources:
                documents.append(document([source], classify(source), source.locator, notices))
    except ExtractionError as exc:
        raise ValueError(str(exc)) from None
    except Exception:
        raise ValueError("Không đọc được nội dung tệp đã tải lên.") from None
    return {
        "documents": documents,
        "attachments": attachments,
        "warnings": list(dict.fromkeys(notices)),
    }
