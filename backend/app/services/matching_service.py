from __future__ import annotations

from dataclasses import dataclass

from app.models.core_models import UserPreference
from app.models.monitoring_models import Notice


@dataclass
class MatchResult:
    score: int
    code: str  # interest_match | possible_eligibility_match | verify_eligibility | matching_off
    label_hi: str
    label_en: str
    label_bho: str
    reasons: list[str]


def compute_notice_match(notice: Notice, pref: UserPreference | None) -> MatchResult:
    """Rank notices softly against optional user preferences without guaranteeing eligibility."""
    if pref is None or not pref.matching_enabled:
        return MatchResult(
            score=0,
            code="matching_off",
            label_hi="सभी सूचनाएं",
            label_en="Matching off",
            label_bho="सभ सूचना",
            reasons=[],
        )

    score = 0
    reasons: list[str] = []
    haystack = f"{notice.title} {notice.raw_content} {notice.organization or ''} {notice.state or ''}".lower()

    if pref.preferred_categories and notice.category in pref.preferred_categories:
        score += 40
        reasons.append(f"Category: {notice.category.replace('_', ' ')}")

    if pref.state and notice.state and pref.state.lower() == notice.state.lower():
        score += 25
        reasons.append(f"State: {notice.state}")
    elif pref.state and pref.state.lower() in haystack:
        score += 15
        reasons.append(f"Mentions state: {pref.state}")

    if pref.district and pref.district.lower() in haystack:
        score += 10
        reasons.append(f"Mentions district: {pref.district}")

    for org in pref.interested_organizations or []:
        if org.strip() and org.strip().lower() in haystack:
            score += 20
            reasons.append(f"Organization: {org}")
            break

    matched_kws = [
        kw for kw in (pref.keywords or []) if kw.strip() and kw.strip().lower() in haystack
    ]
    if matched_kws:
        score += min(len(matched_kws) * 10, 30)
        reasons.append(f"Keywords: {', '.join(matched_kws[:3])}")

    if pref.education_level and pref.education_level.lower() in haystack:
        score += 15
        reasons.append(f"Education hint: {pref.education_level}")
        return MatchResult(
            score=score,
            code="possible_eligibility_match",
            label_hi="आपकी योग्यता से मेल हो सकता है",
            label_en="May match your qualification",
            label_bho="रउआ योग्यता से मिल सकेला",
            reasons=reasons,
        )

    if score >= 35:
        return MatchResult(
            score=score,
            code="interest_match",
            label_hi="आपकी पसंद से मेल खाता है",
            label_en="Matches your interests",
            label_bho="रउआ पसंद से मिलत बा",
            reasons=reasons,
        )

    return MatchResult(
        score=score,
        code="verify_eligibility",
        label_hi="योग्यता जांचना जरूरी है",
        label_en="Please verify eligibility in official notice",
        label_bho="मूल नोटिस में योग्यता जांचीं",
        reasons=reasons,
    )
