# Pitch Deck Psychology — Research Bible

The research basis for `app/services/v4/slide_variants.py` (the variant + narrative
engine) and the `title-only` / functional directives in `slide_author.py`. Every
rule below is encoded into the engine so generated decks obey investor psychology,
not just aesthetics.

Sources are cited inline. Content was paraphrased/condensed for compliance with
licensing restrictions.

---

## 1. The behavioral reality (drives every decision)

- **Total read time ~3 min 44 sec** on the first pass; failing decks are abandoned
  at ~2 min 13 sec. The deck must be fully readable in under 4 minutes with no one
  explaining it. — [DocSend](https://www.docsend.com/blog/what-vcs-really-want-to-see-inside-your-seed-deck/),
  [TechCrunch/DocSend](https://techcrunch.com/2022/09/22/science-of-pitch-decks/)
- **First 3 slides are the filter** — they drive the majority of the decision and
  determine whether the rest is read. — [WhitePage](https://www.whitepage.studio/blog/pitch-deck-statistics)
- **~30% of decks are shared internally before a meeting** → every slide must stand
  alone. — [DocSend via PitchGrade](https://pitchgrade.com/blog/what-investors-read-pitch-deck-docsend-data)
- **Cold deck:** ~2:31 read, 3–5% convert. **Warm intro:** ~4:18 read, 40–50%
  convert. The expectation changes how carefully it's read. — DocSend

### Per-slide time spent (DocSend, funded decks)

| Slide | Time | Implication |
|---|---|---|
| Team | 1:02 | The actual bet — most polished slide |
| Financials | 0:52 | Scrutinized more than founders expect |
| Traction | 0:49 | Show the trajectory, not a number |
| Problem | 0:38 | Filter trigger |
| Solution | 0:33 | Value, not features |
| Business model | 0:30 | Put CAC/LTV here |
| Market size | 0:27 | Show the calculation |
| Competition | 0:22 | Name all, honestly |
| Product | 0:21 | Least time — images parse fast |

Founders over-invest in **product** (least-viewed) and under-invest in **team +
financials** (most-viewed).

Most-questioned slides (build the answers in): **market size** (how was TAM
calculated?), **business model / unit economics** (CAC? LTV?), **traction** (MoM
growth? churn?), **team** (what has each founder done that's relevant?).

---

## 2. Investor psychology

A VC reviews ~1,200 opportunities/year and invests in <10, so rapid pattern-matching
is a survival mechanism. Early "investability" impressions form before rational
evaluation begins. — [Founders' Psyche](https://founderspsyche.substack.com/p/what-vcs-look-for-in-first-30-seconds)

- **Anchoring** — the first impression frames everything after. Strong open → later
  weaknesses look manageable; weak open → small doubts look fatal.
- **Cognitive load** — working memory holds **~4 elements**; beyond that, processing
  degrades. Hence ≤4 concepts / ≤4 bullets per slide; one idea on slides 1–3. —
  [Gilmartin IR](https://gilmartinir.com/considerations-for-visual-content-in-investor-presentations/),
  [UCSD evidence-based design](https://multimedia.ucsd.edu/best-practices/presentation-design.html)
- **Narrative > data** — stories are far more memorable than stat lists; lead with
  narrative, support with numbers; the deck needs an arc with a climax. —
  [WhitePage](https://www.whitepage.studio/blog/how-to-write-a-pitch-deck)
- **Halo effect** — "looks the part" → everything read favorably. A clean, consistent
  visual system reads as a competent team; inconsistency reads as disorder. —
  [The VC Factory](https://thevcfactory.com/startup-pitch-decks/)
- **10/20/30 rule** (Kawasaki) — ~10 slides, 20 minutes, ≥30pt font. — [Viktori](https://viktori.co/10-20-30-rule-in-pitch-decks/)

---

## 3. Canonical structure (Sequoia — the de facto standard)

Order, sequenced the way investors need information:
**purpose → problem → solution → why now → market size → competition → product →
business model → team → financials.** — [Waveup](https://waveup.com/blog/how-to-supercharge-sequoia-pitch-deck-template/)

Sequoia's own partner guidance — open like a James Bond film; the first moments earn
the rest. Open with three slides: **what's changed**, **what you do** (one sentence),
**fast facts** (founded/employees/stage/raise). Then per area: demo the solution;
show market math (users × value, or replacement-market size); name all competitors;
team credentials; **milestones, not costs** for financials. — [Sequoia: How to Present to Investors](https://articles.sequoiacap.com/how-to-present-to-investors)

YC: distil the **5–7 ideas** you want investors to remember. — [Y Combinator](https://www.ycombinator.com/blog/how-to-design-a-better-pitch-deck/)

---

## 4. Per-slide spec (encoded in `_FUNCTION_GUIDE`)

For each: job · investor's silent question · content budget · emotion · emphasis.

- **Cover/Title** — orient not brand; answer "what is this / why care" in 5s. Budget:
  name + ONE value-prop line (focal) + ≤1 category cue. Emotion: calm confidence.
- **Problem** — prove a real, urgent pain; singularity of focus (one problem, not
  five). Budget: one pain, ideally quantified, ≤3 points. Emotion: tension/urgency.
- **Solution** — the obvious answer; value not features; ≤3 benefit pillars;
  understood <30s. Emotion: relief/clarity.
- **Why Now** — the discontinuous shift; one inflection/trend. Emotion: momentum.
- **Market (TAM/SAM/SOM)** — big + granular; show the calculation; avoid the "1% of a
  huge market" trap; ≤4 numbers. Emotion: opportunity.
- **Product** — show core value fast; one screenshot, minimal text (least-viewed by
  design). Emotion: confident.
- **Business Model** — how you make money + why it scales; CAC/LTV here; ≤4 elements.
  Emotion: pragmatic confidence.
- **Traction** — proof; the trajectory (up-and-to-the-right), growth rate; ≤4 metrics.
  Emotion: momentum/energy.
- **Competition** — name all, honestly; 2×2/matrix; ≤4 competitors. Emotion: assertive.
- **Team** — the bet; most time spent; photo + name + title + 2 relevant credentials;
  most polished slide. Emotion: warmth/credibility/trust.
- **Roadmap** — ambition + concrete milestones; 3–4 phases; outcomes not tasks.
- **Financials** — credible, one page, milestones not a wall of figures; ≤4 series.
- **Ask** — ONE raise number + milestones it funds; nothing competing. Emotion: decisive.
- **Closing** — memorable, aspirational, ≤2 elements, heavy whitespace.

---

## 5. The variety problem (encoded in `_LAYOUT_VARIANTS` + `select_variant`)

Sameness across hundreds of decks comes from one layout per slide function. The fix:

1. **2–4 structural variants per canonical layout** (e.g. stat-hero → single-giant /
   metric-quad / stat-row). Same function, different skeleton.
2. **Content-shape affinity + deterministic per-deck seed + adjacent-slide diversity.**
   Pick a variant that fits the data; a per-deck seed (hash of company name/id) rotates
   choices so two companies' decks diverge; neighbouring slides avoid repeating a variant.
3. **Emotional pacing across the arc** — tension → relief → momentum → decisiveness —
   so 12 slides feel like a story, not a template. (Wire `emotional_design_engine` mood
   per slide into the author.)

Supporting modern guidance: AI decks look AI-generated because of "three-box layouts,
identical structure on every slide" — the prescribed fix is to **vary the layouts**;
adaptive layouts reorganize around content instead of breaking. —
[DrLambda](https://blog.drlambda.ai/guides/how-to-make-ai-slides-not-look-ai-generated),
[Presentations.ai](https://www.presentations.ai/blog/how-ai-is-changing-the-way-presentations-are-created)

Academic basis: **PPTAgent** (EMNLP 2025) selects a reference layout per slide
**functional type** then fills it; **AutoPresent** shows program/code generation +
iterative refinement beats free-form. — [arXiv 2501.03936](https://arxiv.org/html/2501.03936),
[arXiv 2501.00912](https://arxiv.org/html/2501.00912v2)
