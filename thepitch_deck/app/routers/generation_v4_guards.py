"""
app/routers/generation_v4_guards.py (FIXED)
Request validators and API guards for V4 generation.
Production-ready with proper refund stage detection.
"""

from fastapi import HTTPException, Depends
from pydantic import BaseModel, validator
from typing import List, Optional
import structlog

logger = structlog.get_logger()


class DeckGenerationRequest(BaseModel):
    """Validated request schema for deck generation."""
    brief: str
    mode: str = "standard"  # standard | premium
    slide_count: int = 10
    visual_direction: str | None = None
    theme_id: str | None = None

    @validator("brief")
    def brief_minimum_length(cls, v):
        if len(v.strip()) < 20:
            raise ValueError("Brief must be >=20 characters to generate meaningful decks.")
        return v.strip()

    @validator("mode")
    def mode_valid(cls, v):
        if v not in ["standard", "premium"]:
            raise ValueError("Mode must be 'standard' or 'premium'.")
        return v

    @validator("slide_count")
    def slide_count_bounds(cls, v):
        if v < 5 or v > 15:
            raise ValueError("Slide count must be 5-15 for optimal narrative density.")
        return v


class CreditGuard:
    """Check user credits before pipeline execution."""
    
    CREDITS_PER_MODE = {
        "standard": 15,
        "premium": 50
    }
    
    REFUND_POLICY = {
        "stage_1": 1.0,   # Full refund
        "stage_2": 1.0,
        "stage_3": 1.0,
        "stage_4": 1.0,
        "stage_5": 1.0,
        "stage_6": 0.5,   # Partial refund
        "stage_7": 0.5,
        "stage_8": 0.25,
        "stage_9": 0.0,   # No refund
        "stage_10": 0.0
    }

    @staticmethod
    def determine_refund_stage(completed_stages: List[str]) -> str:
        """
        Map completed stages to refund tier.
        If pipeline fails between stages, falls back to last successful stage's refund ratio.
        
        Args:
            completed_stages: List of stage names that completed successfully
            
        Returns:
            stage name to use for refund policy lookup
        """
        if not completed_stages:
            return "stage_1"
        
        # Return the last completed stage
        # This ensures we refund based on how far the pipeline progressed
        last_completed = completed_stages[-1]
        
        logger.info(
            "refund_stage_determined",
            completed_stages=completed_stages,
            refund_stage=last_completed
        )
        
        return last_completed

    @staticmethod
    async def check_credits(
        user_id: str,
        mode: str,
        db_client: any
    ) -> bool:
        """
        Check if user has sufficient credits.
        
        Raises:
            HTTPException(402 Payment Required) if insufficient
        """
        required = CreditGuard.CREDITS_PER_MODE.get(mode, 15)
        user = await db_client.users.find_one({"_id": user_id})
        
        if not user or user.get("credits", 0) < required:
            logger.warning(
                "insufficient_credits",
                user_id=user_id,
                required=required,
                available=user.get("credits", 0) if user else 0
            )
            raise HTTPException(
                status_code=402,
                detail=f"Insufficient credits. Required: {required}, Available: {user.get('credits', 0) if user else 0}"
            )
        
        return True

    @staticmethod
    async def deduct_credits(
        user_id: str,
        mode: str,
        db_client: any
    ) -> bool:
        """
        Atomically deduct credits on pipeline start.
        """
        required = CreditGuard.CREDITS_PER_MODE.get(mode, 15)
        
        result = await db_client.users.update_one(
            {"_id": user_id},
            {"$inc": {"credits": -required}}
        )
        
        if result.modified_count == 0:
            logger.error(
                "credit_deduction_failed",
                user_id=user_id,
                amount=required
            )
            return False
        
        logger.info(
            "credits_deducted",
            user_id=user_id,
            amount=required,
            mode=mode
        )
        
        return True

    @staticmethod
    async def refund_credits(
        user_id: str,
        mode: str,
        completed_stages: List[str],
        db_client: any
    ) -> bool:
        """
        Refund credits based on how far pipeline progressed.
        Uses determine_refund_stage to map completed stages to refund policy.
        """
        required = CreditGuard.CREDITS_PER_MODE.get(mode, 15)
        failed_stage = CreditGuard.determine_refund_stage(completed_stages)
        refund_ratio = CreditGuard.REFUND_POLICY.get(failed_stage, 0.0)
        refund_amount = int(required * refund_ratio)
        
        if refund_amount == 0:
            logger.info(
                "no_refund_eligible",
                user_id=user_id,
                failed_stage=failed_stage,
                completed_stages=completed_stages
            )
            return True
        
        result = await db_client.users.update_one(
            {"_id": user_id},
            {"$inc": {"credits": refund_amount}}
        )
        
        if result.modified_count == 0:
            logger.error(
                "refund_failed",
                user_id=user_id,
                amount=refund_amount
            )
            return False
        
        logger.info(
            "credits_refunded",
            user_id=user_id,
            amount=refund_amount,
            failed_stage=failed_stage,
            ratio=refund_ratio,
            completed_stages=completed_stages
        )
        
        return True


def generate_data_request_slide(skeleton: Dict, missing: List[str]) -> Dict:
    """
    Generates a professional 'Data Needed' placeholder slide.
    Called when writer fails to generate slide due to insufficient research data.
    
    Args:
        skeleton: Original slide skeleton
        missing: List of missing data points
        
    Returns:
        Valid slide JSON with status="ok"
    """
    return {
        "status": "ok",
        "headline": "Data Required",
        "subheadline": f"Please provide {len(missing)} key data point(s) for this slide.",
        "body": f"To complete this slide accurately, provide the following information. Once received, we'll automatically regenerate.",
        "bullets": [
            {
                "label": item.replace("_", " ").title(),
                "detail": "Awaiting your input"
            } for item in missing
        ],
        "stat_block": None,
        "visual_note": "Minimal input form card with data submission trigger",
        "citations": [],
        "investor_question_preempted": "Can we complete this slide once you provide the missing data?",
        "missing_data_prompt": {
            "fields": missing,
            "callback_endpoint": f"/api/v4/slide/{skeleton.get('slide_index')}/complete-with-data"
        }
    }


# Usage in router:
# @router.post("/v4/generate")
# async def generate_deck(
#     req: DeckGenerationRequest,
#     user_id: str = Depends(get_user_id),
#     db = Depends(get_db)
# ):
#     # Step 1: Check credits
#     await CreditGuard.check_credits(user_id, req.mode, db)
#     
#     # Step 2: Deduct credits atomically
#     await CreditGuard.deduct_credits(user_id, req.mode, db)
#     
#     completed_stages = []
#     try:
#         # Step 3: Execute pipeline (10 stages)
#         # Track completed stages
#         await stage_1(...)
#         completed_stages.append("stage_1")
#         
#         # ... stages 2-10 ...
#         completed_stages.append("stage_10")
#         
#         deck = await compile_final_deck(...)
#         return {"status": "success", "deck": deck}
#     except Exception as e:
#         # Step 4: Refund on failure
#         await CreditGuard.refund_credits(user_id, req.mode, completed_stages, db)
#         raise
