"""The mandatory fidelity self-check every true-copy conversion must pass
before its output file is written. Compares normalized source text against
normalized converted markdown; anything below the threshold blocks the
write entirely rather than silently accepting a lossy/rewritten result.
"""

from __future__ import annotations

import difflib
from dataclasses import dataclass

# Deliberately strict: this is a "true copy" claim, not a paraphrase. Minor
# residual noise (e.g. an OCR ligature, a converter's whitespace quirk) is
# tolerated up to this ratio; anything below it means real content diverged.
PASS_THRESHOLD = 0.995


@dataclass(frozen=True)
class FidelityResult:
    passed: bool
    ratio: float
    diff_sample: str


def check(normalized_source: str, normalized_output: str) -> FidelityResult:
    if not normalized_source.strip():
        return FidelityResult(False, 0.0, "source text was empty after normalization -- cannot verify fidelity")

    # Diff on word tokens, not raw characters. Two reasons: (1) a "word-for-
    # word" fidelity claim is naturally a word-level comparison, and (2)
    # character-level SequenceMatcher on a full book/long article-length
    # string is dramatically slower (a real full-novel true-copy request
    # measured minutes of 100% CPU at the character level, mere seconds at
    # the word level) since the O(n) autojunk heuristic that keeps
    # SequenceMatcher fast on real text only pays off when there are few
    # enough distinct elements for "popular" elements to be identified --
    # tokenizing into words gets that benefit back, so autojunk=True here.
    source_tokens = normalized_source.split()
    output_tokens = normalized_output.split()

    matcher = difflib.SequenceMatcher(None, source_tokens, output_tokens, autojunk=True)
    ratio = matcher.ratio()
    passed = ratio >= PASS_THRESHOLD

    diff_sample = ""
    if not passed:
        diff_lines = list(
            difflib.unified_diff(source_tokens, output_tokens, lineterm="", n=1)
        )
        diff_sample = " ".join(diff_lines[:80])

    return FidelityResult(passed, ratio, diff_sample)
