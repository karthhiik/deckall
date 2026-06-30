const fs = require('fs');
const data = JSON.parse(fs.readFileSync('d:/deckpronew/compiled2.json', 'utf8'));
const slides = data.compiled_slides || [];
console.log('Slides:', slides.length);

// Check style family and background
slides.forEach((s, i) => {
  const lp = s.layout_params || {};
  const layers = s.background_layers || lp.background_layers || [];
  const lg = layers.find(l => l.type === 'linear-gradient');
  console.log(`  [${i}] ${s.kit_component} | family:${s.style_family_id} | bg_from:${lg && lg.from} | bg_to:${lg && lg.to}`);
});

// Build standalone HTML with srcdoc iframes (most reliable cross-browser)
let page = `<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Synth AI Deck</title>
<style>
* { margin:0; padding:0; box-sizing:border-box; }
body { background:#000; padding:40px 0; display:flex; flex-direction:column; align-items:center; gap:32px; font-family:system-ui; }
.label { color:#555; font-size:11px; font-family:monospace; }
iframe { border:none; border-radius:6px; box-shadow: 0 16px 64px rgba(0,0,0,0.8); }
</style></head><body>
`;

slides.forEach((s, i) => {
  const art = s.artifacts && s.artifacts.html_css_js;
  if (art && art.html && art.html.length > 10) {
    // Build complete standalone HTML document for the iframe
    let slideDoc = `<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=960"><style>${art.css || ''}</style></head><body>${art.html}${art.js ? '<script>'+art.js+'<\/script>' : ''}</body></html>`;
    // Escape for srcdoc attribute
    slideDoc = slideDoc.replace(/&/g, '&amp;').replace(/"/g, '&quot;');
    page += `<p class="label">Slide ${i+1} — ${s.kit_component} — ${s.intent}</p>\n`;
    page += `<iframe srcdoc="${slideDoc}" width="960" height="540" sandbox="allow-same-origin"></iframe>\n`;
  } else {
    page += `<div style="width:960px;height:540px;background:#111;display:flex;align-items:center;justify-content:center;color:#444;border-radius:6px;">Slide ${i+1} — No HTML</div>\n`;
  }
});

page += '</body></html>';
fs.writeFileSync('d:/deckpronew/deck_v2.html', page);
console.log(`Written: deck_v2.html (${page.length} chars)`);
