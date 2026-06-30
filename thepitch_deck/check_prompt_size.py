"""Quick script to measure prompt sizes in llm_designer.py"""
import re

with open('app/services/v4/rendering_engine/llm_designer.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Extract DESIGN_SYSTEM_PROMPT
sys_match = re.search(r'DESIGN_SYSTEM_PROMPT = """(.+?)"""', content, re.DOTALL)
if sys_match:
    sys_prompt = sys_match.group(1)
    print(f"=== DESIGN_SYSTEM_PROMPT ===")
    print(f"  Characters: {len(sys_prompt)}")
    print(f"  Words: {len(sys_prompt.split())}")
    print(f"  Est tokens (~4 chars/token): {len(sys_prompt) // 4}")
    print()

# Extract SLIDE_PROMPT_TEMPLATE
user_match = re.search(r'SLIDE_PROMPT_TEMPLATE = """(.+?)"""', content, re.DOTALL)
if user_match:
    user_prompt = user_match.group(1)
    print(f"=== SLIDE_PROMPT_TEMPLATE ===")
    print(f"  Characters: {len(user_prompt)}")
    print(f"  Words: {len(user_prompt.split())}")
    print(f"  Est tokens: {len(user_prompt) // 4}")
    print()

# Extract INTENT_DIRECTIONS
intent_match = re.search(r'INTENT_DIRECTIONS: dict\[str, str\] = \{(.+?)\n\}', content, re.DOTALL)
if intent_match:
    intent_block = intent_match.group(1)
    print(f"=== INTENT_DIRECTIONS ===")
    print(f"  Total block characters: {len(intent_block)}")
    print(f"  Total block words: {len(intent_block.split())}")
    print(f"  Est tokens: {len(intent_block) // 4}")
    print()

# Calculate total prompt size for a typical slide
print("=== TOTAL PROMPT SIZE (per slide call) ===")
total_sys = len(sys_prompt) if sys_match else 0
total_user = len(user_prompt) if user_match else 0
# Add estimate for: slide_json (~500), design_tokens_json (~800), previous_summary (~300), emotional_brief (~1500)
variable_content = 500 + 800 + 300 + 1500
intent_direction_avg = len(intent_block) // 15 if intent_match else 500  # ~15 intents

total = total_sys + total_user + variable_content + intent_direction_avg
print(f"  System prompt: ~{total_sys} chars")
print(f"  User template: ~{total_user} chars")
print(f"  Variable content (slide/tokens/prev/emotional): ~{variable_content} chars")
print(f"  Intent direction (avg): ~{intent_direction_avg} chars")
print(f"  ---------------------")
print(f"  TOTAL per request: ~{total} chars")
print(f"  TOTAL est tokens: ~{total // 4}")
print()

# Check if the system prompt is actually compact now
print("=== SYSTEM PROMPT CONTENT ===")
if sys_match:
    print(sys_prompt[:500] + "..." if len(sys_prompt) > 500 else sys_prompt)
