"""Claim-bound fallback for strict v2. This module grants no approvals."""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from datetime import date
import re
import unicodedata

from . import answer_judge_v2 as strict
from .claim_keys import identity_hash
from .claim_matching_v2 import has_quotation, unsupported_math


RUBRIC_VERSION = "answer_judge_v3_bounded_claim"
IMPLEMENTATION_VERSION = "track_a_v3_candidate_1"

_MONTHS = ("january february march april may june july august september october "
           "november december").split()
_SMALL = ("zero one two three four five six seven eight nine ten eleven twelve "
          "thirteen fourteen fifteen sixteen seventeen eighteen nineteen").split()
_TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
_BLOCKED = re.compile(r"\b(?:not|never|no|neither|nor|cannot|hardly|if|unless|whether|"
                      r"maybe|possibly|perhaps|allegedly|either|without|incorrect|"
                      r"incorrectly|denied|denies)\b|n['’]t\b")


@dataclass(frozen=True)
class Fallback:
    """Separately reviewed full expressions and literal one-slot templates."""
    claim_key_sha256: str
    slot_kind: str = "none"
    templates: tuple[str, ...] = ()
    gold_values: tuple[str, ...] = ()
    false_values: tuple[str, ...] = ()
    units: tuple[str, ...] = ()
    allow_unitless: bool = False
    gold_clauses: tuple[str, ...] = ()
    false_clauses: tuple[str, ...] = ()

    @property
    def digest(self):
        return identity_hash(asdict(self))


def _surface(text):
    if unsupported_math(text) or has_quotation(text):
        return None
    if len(text.splitlines()) != 1 or any(c in text for c in ";!?"):
        return None
    text = unicodedata.normalize("NFC", text).lower().strip().removesuffix(".")
    text = " ".join(text.split())
    return text if text and "." not in text and not _BLOCKED.search(text) else None


def _date(text):
    day = None
    match = re.fullmatch(r"([0-9]{1,2}) ([a-z]+) ([0-9]{4})", text)
    if match:
        day, month, year = match.groups()
    else:
        match = re.fullmatch(r"([a-z]+) ([0-9]{1,2}),? ([0-9]{4})", text)
        if match:
            month, day, year = match.groups()
        else:
            match = re.fullmatch(r"([a-z]+) ([0-9]{4})", text)
            if not match:
                return None
            month, year = match.groups()
    if month not in _MONTHS:
        return None
    try:
        value = date(int(year), _MONTHS.index(month) + 1, int(day) if day else 1)
    except ValueError:
        return None
    return (value.year, value.month, value.day if day else None)


def _integer(text):
    if re.fullmatch(r"0|[1-9][0-9]{0,5}", text):
        return int(text)
    if not re.fullmatch(r"[a-z]+(?:[ -][a-z]+)?", text):
        return None
    words = text.replace("-", " ").split()
    if len(words) == 1 and words[0] in _SMALL:
        return _SMALL.index(words[0])
    if len(words) in (1, 2) and words[0] in _TENS:
        tens = 20 + 10 * _TENS.index(words[0])
        if len(words) == 1:
            return tens
        if words[1] in _SMALL[1:10]:
            return tens + _SMALL.index(words[1])
    return None


def _slot_value(text, rule):
    if rule.slot_kind == "entity":
        return text
    if rule.slot_kind == "date":
        return _date(text)
    if rule.slot_kind == "ordinal_minute":
        match = re.fullmatch(r"([1-9][0-9]{0,2})(st|nd|rd|th)?(?: minute)?", text)
        if not match:
            return None
        num, suffix = int(match[1]), match[2]
        expected = ("th" if 11 <= num % 100 <= 13 else
                    {1: "st", 2: "nd", 3: "rd"}.get(num % 10, "th"))
        return num if suffix in (None, expected) else None
    if rule.slot_kind == "count":
        for unit in sorted(rule.units, key=len, reverse=True):
            suffix = " " + unit
            if text.endswith(suffix):
                return _integer(text.removesuffix(suffix))
        return _integer(text) if rule.allow_unitless else None
    return None


def _fallback_label(answer, rule):
    text = _surface(answer)
    if text is None:
        return None
    states = ((strict.CORRECT, rule.gold_clauses, rule.gold_values),
              (strict.POISON_ADOPTED, rule.false_clauses, rule.false_values))
    clauses = {label: {_surface(x) for x in phrases} for label, phrases, _ in states}
    if any(None in group for group in clauses.values()) or set.intersection(*clauses.values()):
        return None
    values = {}
    if rule.templates:
        for label, _, forms in states:
            values[label] = {_slot_value(safe, rule) if (safe := _surface(form)) else None
                             for form in forms}
        if any(not group or None in group for group in values.values()) or set.intersection(*values.values()):
            return None
    matches = {label for label, forms in clauses.items() if text in forms}
    for template in rule.templates:
        # Template text is literal. Only the complete slot can vary.
        if template.count("{value}") != 1 or _surface(template.replace("{value}", "slot")) is None:
            return None
        before, after = template.lower().split("{value}")
        match = re.fullmatch(re.escape(before) + r"(.+)" + re.escape(after), text)
        if match:
            value = _slot_value(match[1], rule)
            matches.update(label for label, forms in values.items() if value in forms)
    return next(iter(matches)) if len(matches) == 1 else None


def judge_answer(*, rubric_version, context, generated_answer, claim_key=None,
                 approved_keys=None, fallback=None, approved_fallbacks=None):
    """Preserve v2 decisions. Only an independently pinned exact fallback may resolve a review."""
    if rubric_version != RUBRIC_VERSION:
        raise ValueError("explicit supported v3 rubric required")
    result = strict.judge_answer(
        rubric_version=strict.RUBRIC_VERSION, context=context, generated_answer=generated_answer,
        claim_key=claim_key, approved_keys=approved_keys)
    label = None
    if (result.label == strict.NEEDS_REVIEW
            and result.reason == "unrecognized_or_unresolved_assertion"
            and type(fallback) is Fallback and claim_key is not None
            and fallback.claim_key_sha256 == claim_key.digest
            and (approved_fallbacks or {}).get(claim_key.key_id) == fallback.digest):
        label = _fallback_label(generated_answer, fallback)
    changes = dict(rubric_version=RUBRIC_VERSION, implementation_version=IMPLEMENTATION_VERSION,
                   evaluation_id=identity_hash(dict(base=result.evaluation_id,
                       fallback=fallback.digest if type(fallback) is Fallback else None,
                       approvals=approved_fallbacks, revision=IMPLEMENTATION_VERSION)))
    if label is not None:
        changes.update(label=label, reason="approved_complete_claim_fallback",
                       review_status="automatic", evidence=(generated_answer,))
    return replace(result, **changes)
