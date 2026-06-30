from __future__ import annotations

from app.services.v4.uiux_advisor import evaluate_anti_patterns


def _compiled_slide() -> dict:
    return {
        "artifacts": {
            "kit_jsx": {
                "props_json": {
                    "headline": "Secure edge identity",
                    "body": "Hardware-rooted credentials and offline verification for regulated device fleets.",
                }
            }
        }
    }


def test_advisor_ignores_internal_neon_guidance_and_safe_glow_tokens() -> None:
    issues = evaluate_anti_patterns(
        _compiled_slide(),
        {
            "visual_direction": "secure_edge",
            "anti_patterns": ["unbounded neon"],
            "palette": {
                "background": "#05070d",
                "text_primary": "#f8fafc",
                "accent": "#f59e0b",
            },
            "shape": {
                "shadow_lg": "0 12px 40px rgba(0,0,0,0.12)",
                "shadow_glow": "0 0 40px rgba(0,0,0,0.15)",
            },
        },
    )
    rule_ids = {issue.rule_id for issue in issues}

    assert "avoid.neon_colors" not in rule_ids
    assert "avoid.harsh_shadows" not in rule_ids


def test_advisor_still_flags_true_electric_neon_palette() -> None:
    issues = evaluate_anti_patterns(
        _compiled_slide(),
        {
            "palette": {
                "background": "#020202",
                "text_primary": "#f8fafc",
                "accent": "#00ffff",
            }
        },
    )
    rule_ids = {issue.rule_id for issue in issues}

    assert "avoid.neon_colors" in rule_ids
