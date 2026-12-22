from __future__ import annotations

import difflib
from dataclasses import dataclass, field
from datetime import date

from app.monitoring.extractor import ExtractedNoticeItem


@dataclass
class DetectedChange:
    change_type: str  # new_notice | deadline_changed | content_updated | document_updated
    item: ExtractedNoticeItem
    previous_item: dict | None = None
    previous_deadline_iso: str | None = None
    new_deadline_iso: str | None = None
    extension_days: int | None = None
    summary: str = ""
    diff_details: dict = field(default_factory=dict)


def calculate_deadline_delta_days(old_iso: str | None, new_iso: str | None) -> int | None:
    """Only compute extension/change days when both dates are reliably ISO-formatted."""
    if not old_iso or not new_iso:
        return None
    try:
        old_d = date.fromisoformat(old_iso[:10])
        new_d = date.fromisoformat(new_iso[:10])
        return (new_d - old_d).days
    except ValueError:
        return None


def compare_snapshot_items(
    previous_items: list[dict],
    current_items: list[ExtractedNoticeItem],
) -> list[DetectedChange]:
    """Compare previous snapshot items against newly extracted items."""
    prev_by_fp = {str(item["fingerprint"]): item for item in previous_items if "fingerprint" in item}
    changes: list[DetectedChange] = []

    for curr in current_items:
        prev = prev_by_fp.get(curr.fingerprint)
        if prev is None:
            changes.append(
                DetectedChange(
                    change_type="new_notice",
                    item=curr,
                    summary=f"New notice detected: {curr.title}",
                    diff_details={"kind": "new_notice", "title": curr.title},
                )
            )
            continue

        prev_hash = prev.get("content_hash", "")
        if prev_hash == curr.content_hash:
            continue

        prev_deadline = prev.get("deadline_iso")
        new_deadline = curr.deadline_iso
        prev_docs = sorted(prev.get("document_urls") or [])
        curr_docs = sorted(curr.document_urls or [])

        if prev_deadline and new_deadline and prev_deadline != new_deadline:
            delta = calculate_deadline_delta_days(prev_deadline, new_deadline)
            old_d = date.fromisoformat(prev_deadline[:10])
            new_d = date.fromisoformat(new_deadline[:10])
            if delta is not None and delta > 0:
                msg = (
                    f"Previous deadline: {old_d.strftime('%d %B %Y')}. "
                    f"Updated deadline: {new_d.strftime('%d %B %Y')}. "
                    f"The deadline has been extended by {delta} days."
                )
            elif delta is not None and delta < 0:
                msg = (
                    f"Previous deadline: {old_d.strftime('%d %B %Y')}. "
                    f"Updated deadline: {new_d.strftime('%d %B %Y')}. "
                    f"The deadline has been moved earlier by {abs(delta)} days."
                )
            else:
                msg = f"Deadline changed from {prev_deadline} to {new_deadline}."
            changes.append(
                DetectedChange(
                    change_type="deadline_changed",
                    item=curr,
                    previous_item=prev,
                    previous_deadline_iso=prev_deadline,
                    new_deadline_iso=new_deadline,
                    extension_days=delta,
                    summary=msg,
                    diff_details={
                        "kind": "deadline_changed",
                        "previous_deadline": prev_deadline,
                        "new_deadline": new_deadline,
                        "extension_days": delta,
                        "previous_title": prev.get("title"),
                        "new_title": curr.title,
                    },
                )
            )
            continue

        if prev_docs != curr_docs:
            added_docs = [d for d in curr_docs if d not in prev_docs]
            removed_docs = [d for d in prev_docs if d not in curr_docs]
            changes.append(
                DetectedChange(
                    change_type="document_updated",
                    item=curr,
                    previous_item=prev,
                    summary="Linked document(s) changed on this notice.",
                    diff_details={
                        "kind": "document_updated",
                        "added_documents": added_docs,
                        "removed_documents": removed_docs,
                    },
                )
            )
            continue

        # Meaningful text diff excerpt
        prev_lines = (prev.get("content") or "").splitlines()
        curr_lines = curr.content.splitlines()
        unified = list(difflib.unified_diff(prev_lines, curr_lines, lineterm="", n=1))[:20]
        changes.append(
            DetectedChange(
                change_type="content_updated",
                item=curr,
                previous_item=prev,
                summary="Notice content has been updated.",
                diff_details={
                    "kind": "content_updated",
                    "previous_title": prev.get("title"),
                    "new_title": curr.title,
                    "previous_excerpt": (prev.get("content") or "")[:400],
                    "new_excerpt": curr.content[:400],
                    "diff_lines": unified,
                },
            )
        )

    return changes
