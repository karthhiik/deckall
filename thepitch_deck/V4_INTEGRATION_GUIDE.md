"""
INTEGRATION GUIDE: Wiring V2 into existing V1 content_pipeline.py

FILE: app/services/v4/content_pipeline.py
ACTION: Replace 3 import lines (lines 32-35 in the file you showed)

BEFORE (Current V1):
"""

# Line 32: Old import
from app.services.v4.skeleton_planner import SkeletonPlanner, DeckSkeleton
# Line 33: Old import
from app.services.v4.parallel_writer import ParallelWriter, GeneratedSlide
# Line 34: Old import (doesn't exist yet)
# Line 35: Old import
from app.services.v4.critic_engine import CriticEngine, CriticReport

"""

AFTER (New V2 adapters):
"""

# Line 32: NEW - Use adapter
from app.services.v4.adapter_v2 import ParallelWriterV2 as ParallelWriter, generate_data_request_slide
# Line 33: NEW - Use adapter
from app.services.v4.adapter_v2 import CriticEngineV2 as CriticEngine
# Line 34: NEW - Keep existing imports but add VisualQA
from app.services.v4.skeleton_planner import SkeletonPlanner, DeckSkeleton
from app.services.v4.parallel_writer import GeneratedSlide
from app.services.v4.critic_engine import CriticReport
from app.services.v4.adapter_v2 import VisualQAV2

"""

FULL REPLACEMENT TEXT (lines 32-35):
Copy and paste this into your content_pipeline.py, replacing the old imports:
"""

# ==================== V4 IMPORTS ====================
# V2 Adapters (new functional pipeline)
from app.services.v4.adapter_v2 import (
    ParallelWriterV2 as ParallelWriter,
    CriticEngineV2 as CriticEngine,
    VisualQAV2,
    generate_data_request_slide,
)

# V1 Base classes and data structures
from app.services.v4.skeleton_planner import SkeletonPlanner, DeckSkeleton
from app.services.v4.parallel_writer import GeneratedSlide
from app.services.v4.critic_engine import CriticReport
from app.services.v4.research_collector import ResearchCollector, ResearchPacket
from app.services.v4.design_resolver import resolve_design_tokens

# ====================================================


"""

THAT'S IT!

The rest of content_pipeline.py stays exactly the same because:
1. ParallelWriterV2 has identical .write_all() interface as ParallelWriter
2. CriticEngineV2 has identical .evaluate() interface as CriticEngine
3. SkeletonPlanner is unchanged
4. GeneratedSlide and CriticReport structures are unchanged

The adapters handle all the conversion internally.

BENEFITS:
✅ Zero changes to business logic in content_pipeline.py
✅ V2 quality gates automatically active
✅ Fallback to data request slides on insufficient data
✅ Full structlog tracing for every adapter call
✅ Resilient error handling (degrades gracefully)
✅ Production-ready tomorrow

TESTING CHECKLIST after deploy:
□ Generate 3 test decks
□ Verify ZERO cross-slide repetition
□ Check every stat has citation hover state
□ Verify no two consecutive slides share layout kit
□ Run "Banned Word" test: grep exported JSON for banned phrases (must be 0)
□ Run "Placeholder" test: grep for TBD/placeholder (must be 0)
□ Load test: 5 concurrent generations
□ Export to PDF/PPTX: fonts must be embedded, text selectable
"""
