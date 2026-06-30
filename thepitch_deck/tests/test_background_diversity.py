from app.services.v4.parallel_writer import GeneratedSlide
from app.services.v4.visual_contract import apply_visual_contract
from app.services.v4.visual_rhythm import apply_visual_rhythm


def test_visual_rhythm_assigns_diverse_background_signatures() -> None:
    intents = [
        "title",
        "problem",
        "solution",
        "how_it_works",
        "comparison",
        "traction",
        "market",
        "business_model",
        "roadmap",
        "ask",
    ]
    slides = [
        GeneratedSlide(
            index=i,
            intent=intent,
            layout="diagram" if intent == "how_it_works" else "comparison" if intent == "comparison" else "split",
            headline=f"Slide {i}",
            diagram={"nodes": [{"id": "a", "label": "A"}, {"id": "b", "label": "B"}], "edges": [{"from": "a", "to": "b"}]}
            if intent == "how_it_works"
            else None,
            comparison={
                "columns": [{"name": "Legacy"}, {"name": "Barise"}],
                "rows": [{"feature": "Evidence", "values": ["Weak", "Strong"]}],
            }
            if intent == "comparison"
            else None,
        )
        for i, intent in enumerate(intents)
    ]
    for slide in slides:
        apply_visual_contract(slide)

    report = apply_visual_rhythm(slides)
    signatures = [slide.layout_params["background_signature"] for slide in slides]
    strategies = [slide.layout_params["deck_background_strategy"] for slide in slides]

    assert report["schema_version"] == "deck-visual-rhythm.v2"
    assert len(set(strategies)) >= 3
    assert len(set(signatures)) >= 3
    for index in range(2, len(signatures)):
        assert not (
            signatures[index] == signatures[index - 1] == signatures[index - 2]
        )
    assert all(slide.layout_params["design_contract_v3"]["version"] == "design-contract-v3" for slide in slides)
