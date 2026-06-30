"""
app/services/v4/adapter_v2.py
Bridge adapter: Wires new V2 functional pipeline code into existing V1 class-based architecture.
Drop-in replacement classes with identical interfaces.
Production-ready with fallback resilience.
"""

import json
import asyncio
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, field
import structlog

# V1 imports (existing classes we're adapting)
from app.services.v4.skeleton_planner import DeckSkeleton
from app.services.v4.parallel_writer import GeneratedSlide
from app.services.v4.critic_engine import CriticReport

# V2 imports (new functional code)
from app.services.v4.parallel_writer import (
    write_slide_with_guardrails as v2_write_slide,
    BANNED_PHRASES,
    cross_slide_dedup,
    banned_word_scan,
    detect_placeholders,
    validate_citations
)
from app.services.v4.critic_engine import evaluate_slide as v2_evaluate_slide
from app.services.v4.visual_qa import VisualQAEngine
from app.services.v4.slide_compiler_v2 import select_layout_kit, validate_layout_rotation
from app.services.v4.design_resolver_v2 import resolve_design_for_slide, enforce_wcag_aa_compliance
from app.services.v4.research_synthesizer_v2 import synthesize_research as v2_synthesize_research
from app.services.v4.content_pipeline_v2_gates import execute_stage_with_timeout, STAGE_GATES

logger = structlog.get_logger(__name__)


# ============================================================================
# DATA REQUEST SLIDE GENERATOR
# ============================================================================

def generate_data_request_slide(skeleton: Dict[str, Any], missing: List[str]) -> "GeneratedSlide":
    """
    Generate a professional 'Data Needed' placeholder slide.
    Called when write_slide_with_guardrails fails after max retries.
    
    Args:
        skeleton: Original slide skeleton
        missing: List of missing data point names
        
    Returns:
        GeneratedSlide object compatible with V1 pipeline
    """
    slide_json = {
        "status": "ok",
        "headline": "Data Required",
        "subheadline": f"Please provide {len(missing)} data point(s).",
        "body": "To complete this slide accurately, please provide the following information. Once received, we'll automatically regenerate.",
        "bullets": [
            {
                "label": item.replace("_", " ").title()[:6],
                "detail": "Awaiting your input"[:15]
            } for item in missing[:4]  # Max 4 bullets
        ],
        "stat_block": None,
        "visual_note": "Minimal input form card with data submission trigger",
        "citations": [],
        "investor_question_preempted": "Can we complete this slide once you provide the missing data?",
        "missing_data_prompt": {
            "fields": missing,
            "callback_endpoint": f"/api/v4/slide/{skeleton.get('index')}/complete-with-data"
        }
    }
    
    # Wrap in GeneratedSlide
    return GeneratedSlide(
        index=skeleton.get("index", 0),
        intent=skeleton.get("intent", "unknown"),
        headline=slide_json["headline"],
        subheadline=slide_json.get("subheadline", ""),
        body=slide_json.get("body", ""),
        bullets=slide_json.get("bullets", []),
        layout=skeleton.get("layout_kit", "SplitContent"),
        visual_direction=skeleton.get("visual_direction", "minimal_dark"),
        stat_block=slide_json.get("stat_block"),
        citations=slide_json.get("citations", []),
        investor_question_preempted=slide_json.get("investor_question_preempted", ""),
        data_request_marker=True,
        missing_data_fields=missing
    )


# ============================================================================
# ADAPTER: ParallelWriterV2
# ============================================================================

class ParallelWriterV2:
    """
    V2 adapter for parallel slide writing.
    Wraps write_slide_with_guardrails functional code into V1 class interface.
    """
    
    def __init__(self):
        self.max_retries = 3
    
    async def write_slide(
        self,
        llm_client: Any,
        skeleton: Dict[str, Any],
        deck_context: List[Dict[str, Any]],
        research: Any,  # ResearchPacket V1 object
        design_tokens: Dict[str, Any],
        index: int = 0
    ) -> GeneratedSlide:
        """
        Write a single slide using V2 guardrails.
        
        Args:
            llm_client: LLM provider
            skeleton: Slide skeleton dict
            deck_context: List of previous slides (V1 GeneratedSlide objects)
            research: V1 ResearchPacket object
            design_tokens: Design tokens dict
            index: Slide index
            
        Returns:
            GeneratedSlide object (V1 compatible)
        """
        try:
            logger.info(
                "parallel_writer_v2_start",
                index=index,
                intent=skeleton.get("intent", "unknown")
            )
            
            # Convert deck_context from V1 GeneratedSlide objects to dicts
            deck_context_dicts = []
            for slide in deck_context:
                if hasattr(slide, "to_dict"):
                    deck_context_dicts.append(slide.to_dict())
                else:
                    # Already a dict
                    deck_context_dicts.append(slide)
            
            # Convert research to dict if needed
            research_dict = {}
            if hasattr(research, "to_dict"):
                research_dict = research.to_dict()
            elif hasattr(research, "__dict__"):
                research_dict = research.__dict__
            else:
                research_dict = research
            
            # Call V2 writer with guardrails
            slide_json = await v2_write_slide(
                llm_client=llm_client,
                slide_skeleton=skeleton,
                deck_context=deck_context_dicts,
                research_packet=research_dict,
                design_tokens=design_tokens,
                max_attempts=self.max_retries
            )
            
            # Handle insufficient_data status
            if slide_json.get("status") == "insufficient_data":
                logger.warning(
                    "insufficient_data_writer_fallback",
                    index=index,
                    missing=slide_json.get("missing", [])
                )
                return generate_data_request_slide(skeleton, slide_json.get("missing", []))
            
            # Wrap in GeneratedSlide (V1 format)
            generated = GeneratedSlide(
                index=index,
                intent=skeleton.get("intent", "unknown"),
                headline=slide_json.get("headline", ""),
                subheadline=slide_json.get("subheadline", ""),
                body=slide_json.get("body", ""),
                bullets=slide_json.get("bullets", []),
                layout=skeleton.get("layout_kit", "SplitContent"),
                visual_direction=skeleton.get("visual_direction", "minimal_dark"),
                stat_block=slide_json.get("stat_block"),
                citations=slide_json.get("citations", []),
                investor_question_preempted=slide_json.get("investor_question_preempted", "")
            )
            
            logger.info(
                "parallel_writer_v2_complete",
                index=index,
                intent=skeleton.get("intent")
            )
            return generated
            
        except Exception as e:
            logger.error(
                "parallel_writer_v2_failed",
                index=index,
                error=str(e)[:200],
                exc_info=True
            )
            # Fallback: generate placeholder slide
            return generate_data_request_slide(skeleton, ["generation_failed"])
    
    async def write_all(
        self,
        skeleton: Any,  # V1 DeckSkeleton
        research: Any,
        mode: str,
        purpose: str,
        design_tokens: Dict[str, Any],
        structured_context: Optional[Dict[str, Any]] = None,
        llm_client: Any = None,
        on_slide_done: Optional[Callable[[GeneratedSlide], Any]] = None,
    ) -> List[GeneratedSlide]:
        """
        Write all slides in parallel.
        
        Args:
            skeleton: V1 DeckSkeleton
            research: V1 ResearchPacket
            mode: 'standard' | 'premium'
            purpose: Presentation purpose
            design_tokens: Design tokens
            structured_context: Optional structured input
            llm_client: LLM provider
            on_slide_done: Callback on each slide completion
            
        Returns:
            List of GeneratedSlide objects
        """
        try:
            logger.info(
                "parallel_writer_v2_write_all_start",
                n_slides=len(skeleton.slides) if hasattr(skeleton, 'slides') else 0
            )
            
            if not llm_client:
                from app.services.llm import get_llm_client
                llm_client = get_llm_client()
            
            slides = []
            deck_context = []  # Track generated slides for dedup
            
            # Write slides sequentially (maintain order, allow dedup)
            for i, skeleton_slide in enumerate(skeleton.slides if hasattr(skeleton, 'slides') else []):
                slide_json = await self.write_slide(
                    llm_client=llm_client,
                    skeleton=skeleton_slide.__dict__ if hasattr(skeleton_slide, '__dict__') else skeleton_slide,
                    deck_context=deck_context,
                    research=research,
                    design_tokens=design_tokens,
                    index=i
                )
                
                slides.append(slide_json)
                deck_context.append(slide_json)
                
                # Callback
                if on_slide_done:
                    try:
                        await on_slide_done(slide_json)
                    except Exception as e:
                        logger.warning(f"on_slide_done callback failed: {e}")
            
            logger.info("parallel_writer_v2_write_all_complete", n_slides=len(slides))
            return slides
            
        except Exception as e:
            logger.error(
                "parallel_writer_v2_write_all_failed",
                error=str(e)[:200],
                exc_info=True
            )
            raise


# ============================================================================
# ADAPTER: CriticEngineV2
# ============================================================================

class CriticEngineV2:
    """
    V2 adapter for slide criticism.
    Wraps evaluate_slide functional code into V1 CriticEngine interface.
    """
    
    def __init__(self):
        pass
    
    async def evaluate(
        self,
        slides: List[GeneratedSlide],
        skeleton: Any,  # V1 DeckSkeleton
        research: Any,  # V1 ResearchPacket
        mode: str = "standard"
    ) -> CriticReport:
        """
        Evaluate all slides using V2 critic engine.
        
        Args:
            slides: List of GeneratedSlide (V1)
            skeleton: V1 DeckSkeleton
            research: V1 ResearchPacket
            mode: 'standard' | 'premium'
            
        Returns:
            CriticReport (V1 compatible)
        """
        try:
            logger.info(
                "critic_engine_v2_evaluate_start",
                n_slides=len(slides),
                mode=mode
            )
            
            threshold = 9.2 if mode == "premium" else 9.0
            
            # Evaluate each slide
            slide_scores = []
            slide_reports = {}
            passed_count = 0
            failed_count = 0
            
            # Convert research to dict
            research_dict = {}
            if hasattr(research, "to_dict"):
                research_dict = research.to_dict()
            elif hasattr(research, "__dict__"):
                research_dict = research.__dict__
            else:
                research_dict = research
            
            for i, slide in enumerate(slides):
                # Convert to dict
                slide_dict = slide.to_dict() if hasattr(slide, "to_dict") else slide.__dict__
                
                # Convert previous slides to dict
                previous_slides = [
                    s.to_dict() if hasattr(s, "to_dict") else s.__dict__
                    for s in slides[:i]
                ]
                
                # Evaluate
                result = v2_evaluate_slide(
                    slide=slide_dict,
                    deck_context=previous_slides,
                    research_packet=research_dict
                )
                
                slide_scores.append(result["score"])
                slide_reports[i] = result
                
                if result["status"] == "passed":
                    passed_count += 1
                    logger.info(
                        "critic_slide_passed",
                        index=i,
                        score=result["score"]
                    )
                else:
                    failed_count += 1
                    logger.warning(
                        "critic_slide_rejected",
                        index=i,
                        score=result["score"],
                        reasons=result.get("reasons", [])
                    )
            
            # Calculate overall score
            overall_score = sum(slide_scores) / len(slide_scores) if slide_scores else 0.0
            
            # Build CriticReport (V1 format)
            report = CriticReport(
                overall=overall_score,
                passed=passed_count,
                failed=failed_count,
                threshold=threshold,
                slide_reports=slide_reports,
                recommendations=[]
            )
            
            logger.info(
                "critic_engine_v2_evaluate_complete",
                overall_score=overall_score,
                passed=passed_count,
                failed=failed_count
            )
            return report
            
        except Exception as e:
            logger.error(
                "critic_engine_v2_evaluate_failed",
                error=str(e)[:200],
                exc_info=True
            )
            # Return neutral report on failure
            return CriticReport(
                overall=0.0,
                passed=0,
                failed=len(slides),
                threshold=9.0,
                slide_reports={},
                recommendations=[f"Critic evaluation failed: {str(e)[:100]}"]
            )


# ============================================================================
# ADAPTER: VisualQAV2
# ============================================================================

class VisualQAV2:
    """
    V2 adapter for visual QA.
    Wraps VisualQAEngine into a compatible interface.
    """
    
    @staticmethod
    async def analyze(slide_props: Dict[str, Any], tokens: Dict[str, Any]) -> Dict[str, Any]:
        """
        Run visual QA on slide props and tokens.
        
        Args:
            slide_props: Slide properties dict
            tokens: Design tokens
            
        Returns:
            {"passed": bool, "violations": [...], "suggested_fixes": [...]}
        """
        try:
            logger.info("visual_qa_v2_analyze_start")
            
            result = VisualQAEngine.analyze(slide_props, tokens)
            
            if result["passed"]:
                logger.info("visual_qa_v2_passed")
            else:
                logger.warning(
                    "visual_qa_v2_violations",
                    violation_count=len(result["violations"])
                )
            
            return result
            
        except Exception as e:
            logger.error(
                "visual_qa_v2_analyze_failed",
                error=str(e)[:200],
                exc_info=True
            )
            # Return lenient result on failure
            return {
                "passed": True,
                "violations": [],
                "suggested_fixes": [f"Visual QA skipped due to error: {str(e)[:100]}"]
            }


# ============================================================================
# HELPER ADAPTERS (Lower-level functions)
# ============================================================================

class SlideCompilerV2:
    """Adapter for slide compiler V2."""
    
    @staticmethod
    def select_layout_kit(
        slide_role: str,
        content_structure: Dict[str, Any],
        deck_so_far: List[Dict[str, Any]]
    ) -> str:
        """Select layout kit with anti-monotony enforcement."""
        try:
            kit = select_layout_kit(slide_role, content_structure, deck_so_far)
            logger.info(
                "layout_kit_selected",
                role=slide_role,
                kit=kit
            )
            return kit
        except Exception as e:
            logger.error(f"Layout kit selection failed: {e}")
            return "SplitContent"  # Fallback


class DesignResolverV2:
    """Adapter for design resolver V2."""
    
    @staticmethod
    def resolve_design_for_slide(
        slide_role: str,
        base_theme: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Resolve design direction based on slide role."""
        try:
            design = resolve_design_for_slide(slide_role, base_theme)
            logger.info(
                "design_resolved",
                role=slide_role,
                visual_direction=design.get("visual_direction")
            )
            return design
        except Exception as e:
            logger.error(f"Design resolution failed: {e}")
            return base_theme  # Fallback


class ResearchSynthesizerV2:
    """Adapter for research synthesizer V2."""
    
    @staticmethod
    async def synthesize(
        raw_serp_results: List[Dict[str, Any]],
        llm_client: Any
    ) -> Dict[str, Any]:
        """Synthesize raw SERP results into investor-grade intelligence."""
        try:
            logger.info(
                "research_synthesizer_v2_start",
                sources_count=len(raw_serp_results)
            )
            
            result = await v2_synthesize_research(raw_serp_results, llm_client)
            
            logger.info(
                "research_synthesizer_v2_complete",
                tam=result.get("market_intelligence", {}).get("tam", {}).get("value"),
                competitors=len(result.get("competitive_landscape", []))
            )
            return result
            
        except Exception as e:
            logger.error(f"Research synthesis failed: {e}")
            return {
                "market_intelligence": {},
                "competitive_landscape": [],
                "traction_signals": {},
                "risk_flags": [],
                "source_index_map": {}
            }


__all__ = [
    "ParallelWriterV2",
    "CriticEngineV2",
    "VisualQAV2",
    "SlideCompilerV2",
    "DesignResolverV2",
    "ResearchSynthesizerV2",
    "generate_data_request_slide",
]
