#!/usr/bin/env python3
"""Cross-deck uniqueness QA — the check the aesthetic QA was missing.

Fingerprints each deck's STRUCTURE (which design system + layout archetypes it
uses) and asserts that different decks don't all collapse to the same template.
Reads the static HTML directly (the archetype classes are in the markup).
"""
import sys
import re
from pathlib import Path

FILES = sys.argv[1:] or [
    "qa_outputs/carbonloop_premium_v2.html",
    "qa_outputs/stress_fintech.html",
    "qa_outputs/stress_ai.html",
    "qa_outputs/stress_consumer.html",
    "qa_outputs/stress_healthcare.html",
]

# (label, regex) — distinctive structural markers (searched in body, not CSS)
MARKERS = [
    ("card", r'sys-card-(\w+)'),
    ("title", r'title-(center|split)'),
    ("traction", r'(trac-split|trac-list)'),
    ("ask", r'(ask-split|ask-anchor)'),
    ("market", r'(market-stack|split wide rev)'),
    ("business", r'(biz-split)'),
    ("competition", r'(cmp-rows|vs-card)'),
]


def fingerprint(html: str) -> dict:
    # Strip the <style> block so we measure ACTUAL usage, not CSS definitions.
    body = re.sub(r"<style.*?</style>", "", html, flags=re.S)
    fp = {}
    mcard = re.search(r'id="dk" class="sys-card-(\w+)"', html)
    fp["card"] = mcard.group(1) if mcard else "default"
    for label, rx in MARKERS[1:]:
        m = re.search(rx, body)
        fp[label] = (m.group(1) if m.lastindex else m.group(0)) if m else "default"
    return fp


def main() -> int:
    rows = []
    for f in FILES:
        p = Path(f)
        if not p.exists():
            print(f"[skip] {f} (missing)")
            continue
        rows.append((p.stem, fingerprint(p.read_text(encoding="utf-8"))))

    if not rows:
        print("[ERR] no decks found")
        return 2

    labels = [m[0] for m in MARKERS]
    print(f"\nUNIQUENESS QA — {len(rows)} decks\n" + "-" * 110)
    print(f"{'DECK':<28}" + "".join(f"{l:<14}" for l in labels))
    print("-" * 110)
    sigs = []
    for name, fp in rows:
        sig = tuple(fp[l] for l in labels)
        sigs.append(sig)
        print(f"{name[:26]:<28}" + "".join(f"{str(fp[l])[:12]:<14}" for l in labels))
    distinct = len(set(sigs))
    print("-" * 110)
    print(f"distinct structural fingerprints: {distinct} / {len(sigs)}")
    ok = distinct >= max(2, len(sigs) - 1) or len(sigs) == 1
    print("VARIETY OK" if ok else "TOO MUCH SAMENESS — needs more variation")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
