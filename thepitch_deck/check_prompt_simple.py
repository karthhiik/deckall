"""
Measure prompt sizes directly from files without importing app modules
"""
import re

# Read the llm_designer file
with open('app/services/v4/rendering_engine/llm_designer.py', 'r', encoding='utf-8') as f:
    llm_designer = f.read()

# Read the emotional_design_engine file
with open('app/services/v4/rendering_engine/design_primitives/emotional_design_engine.py', 'r', encoding='utf-8') as f:
    emotional_engine = f.read()

# Read slide_compositor.py
with open('app/services/v4/rendering_engine/slide_compositor.py', 'r', encoding='utf-8') as f:
    compositor = f.read()

print("=" * 70)
print("ACTUAL PROMPT SIZE ANALYSIS FOR KIMI-K2.6")
print("=" * 70)
print()

# 1. DESIGN_SYSTEM_PROMPT
sys_match = re.search(r'DESIGN_SYSTEM_PROMPT = """(.+?)"""', llm_designer, re.DOTALL)
sys_prompt = sys_match.group(1) if sys_match else ""
print(f"1. DESIGN_SYSTEM_PROMPT (system message):")
print(f"   Characters: {len(sys_prompt)}")
print(f"   Est tokens (~4 chars): ~{len(sys_prompt) // 4}")
print()

# 2. SLIDE_PROMPT_TEMPLATE (static part)
user_match = re.search(r'SLIDE_PROMPT_TEMPLATE = """(.+?)"""', llm_designer, re.DOTALL)
user_template = user_match.group(1) if user_match else ""
print(f"2. SLIDE_PROMPT_TEMPLATE (user message template):")
print(f"   Characters: {len(user_template)}")
print(f"   Est tokens: ~{len(user_template) // 4}")
print()

# 3. INTENT_DIRECTIONS (one gets injected per slide)
intent_match = re.search(r'INTENT_DIRECTIONS: dict\[str, str\] = \{(.+?)\n\}', llm_designer, re.DOTALL)
intent_block = intent_match.group(1) if intent_match else ""
# Count individual directions
intent_entries = re.findall(r'"([a-z_]+)":\s*\(\s*"(.+?)"\s*\)', llm_designer, re.DOTALL)
avg_intent = sum(len(e[1]) for e in intent_entries) // max(1, len(intent_entries))
print(f"3. INTENT_DIRECTIONS ({len(intent_entries)} intents):")
print(f"   Average per intent: {avg_intent} chars")
print(f"   Largest: {max(len(e[1]) for e in intent_entries) if intent_entries else 0} chars")
print()

# 4. CSS_RECIPES in emotional_design_engine (these get injected)
css_recipes = re.findall(r'CSSRecipe\(\s*"([^"]+)",\s*"([^"]+)",\s*"""(.+?)"""', emotional_engine, re.DOTALL)
total_recipe_chars = sum(len(r[2]) for r in css_recipes)
print(f"4. CSS RECIPES ({len(css_recipes)} recipes):")
print(f"   Total CSS code chars: {total_recipe_chars}")
print(f"   Avg per recipe: {total_recipe_chars // max(1, len(css_recipes))} chars")
# Note: typically 2-3 recipes are selected per slide
print(f"   Est per slide (3 recipes): ~{(total_recipe_chars // max(1, len(css_recipes))) * 3} chars")
print()

# 5. format_brief_for_llm output estimate
# This builds: emotion summary, color palette, composition, typography, CSS techniques, accent, forbidden
# Looking at the function, it's roughly:
# - Header lines: ~100 chars
# - Color palette block: ~300 chars
# - Composition recipe (name + desc + CSS snippet): ~400 chars  
# - Typography recipe: ~400 chars
# - CSS techniques (3 recipes × ~500 each): ~1500 chars
# - Accent + forbidden: ~300 chars
estimated_brief = 100 + 300 + 400 + 400 + 1500 + 300
print(f"5. EMOTIONAL_BRIEF (format_brief_for_llm output):")
print(f"   Estimated chars: ~{estimated_brief}")
print()

# 6. slide_compositor format_compositor_brief
# Has layout_decision + color_assignment
compositor_brief = 400  # estimate
print(f"6. COMPOSITOR_BRIEF:")
print(f"   Estimated chars: ~{compositor_brief}")
print()

# 7. Variable content (slide data + design tokens + previous summary)
slide_json = 500  # typical slide with stats/bullets
design_tokens_json = 800  # formatted tokens
previous_summary = 300  # last 3 slides
print(f"7. VARIABLE CONTENT:")
print(f"   slide_json: ~{slide_json} chars")
print(f"   design_tokens_json: ~{design_tokens_json} chars")
print(f"   previous_summary: ~{previous_summary} chars")
print()

# TOTAL
total_system = len(sys_prompt)
total_user = (len(user_template) - 200  # minus placeholders
              + avg_intent              # intent direction
              + estimated_brief         # emotional brief
              + compositor_brief        # compositor brief
              + slide_json + design_tokens_json + previous_summary)

print("=" * 70)
print("TOTAL PROMPT SIZE (per slide)")
print("=" * 70)
print(f"System message: ~{total_system} chars (~{total_system // 4} tokens)")
print(f"User message: ~{total_user} chars (~{total_user // 4} tokens)")
print(f"GRAND TOTAL: ~{total_system + total_user} chars (~{(total_system + total_user) // 4} tokens)")
print()
print("=" * 70)
print("THE PROBLEM:")
print("=" * 70)
print()
print("You said Kimi-K2.6 chokes on 3000+ words.")
print(f"Current prompt is: ~{(total_system + total_user) // 5} words")
print()
print("The BIGGEST contributors:")
print(f"  1. emotional_brief (CSS recipes): ~{estimated_brief} chars")
print(f"  2. design_tokens_json: ~{design_tokens_json} chars")
print(f"  3. intent_direction (avg): ~{avg_intent} chars")
print()
print("To get to ~600 chars, you need to cut:")
print(f"  - Current total: ~{total_system + total_user} chars")
print(f"  - Target: ~2400 chars (600 tokens × 4)")
print(f"  - Need to cut: ~{(total_system + total_user) - 2400} chars")
