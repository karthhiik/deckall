"""Quick test of the cleaning function"""
import re

def _clean_llm_html(raw: str) -> str:
    """Clean up the LLM response to extract just the HTML."""
    # Strip markdown code fences
    cleaned = re.sub(r'^```(?:html)?\s*\n?', '', raw.strip())
    cleaned = re.sub(r'\n?```\s*$', '', cleaned.strip())
    
    # Remove any leading explanation text before the first HTML tag
    match = re.search(r'<\w', cleaned)
    if match and match.start() > 0:
        prefix = cleaned[:match.start()].strip()
        if prefix and not prefix.startswith('<'):
            cleaned = cleaned[match.start():]
    
    return cleaned.strip()


# Test with the FULL response we got
full_response = '''```html
<style>
  @keyframes pulse-glow {
    50% { opacity: .5; transform: scale(1.1); }
  }
</style>

<div style="display:grid;height:100%">
  Content here
</div>
```'''

cleaned = _clean_llm_html(full_response)
print(f"Original starts with: {repr(full_response[:30])}")
print(f"Cleaned starts with: {repr(cleaned[:50])}")
print(f"Starts with '<': {cleaned.startswith('<')}")
print(f"\nFull cleaned output:")
print(cleaned)
