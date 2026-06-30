const fs = require('fs');
const data = JSON.parse(fs.readFileSync('d:/deckpronew/compiled.json', 'utf8'));
const slides = data.compiled_slides || [];
console.log('Slides:', slides.length);

// Check what we actually have
slides.forEach((s, i) => {
  const art = s.artifacts && s.artifacts.html_css_js;
  const hasHtml = art && art.html && art.html.length > 10;
  console.log(`  [${i}] ${s.kit_component} | intent:${s.intent} | html:${hasHtml ? art.html.length + 'chars' : 'NONE'} | css:${art && art.css ? art.css.length + 'chars' : 'NONE'}`);
});

// Build a single HTML page with all slides rendered inline (no iframes)
let page = `<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>Synth AI — Series B Deck (Pure Backend Output)</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<style>
* { margin: 0; padding: 0; box-sizing: border-box; }
body { background: #000; padding: 60px 0; display: flex; flex-direction: column; align-items: center; gap: 48px; }
.slide-wrapper { position: relative; width: 960px; height: 540px; overflow: hidden; border-radius: 8px; box-shadow: 0 24px 80px rgba(0,0,0,0.6); }
.slide-label { color: #555; font-family: monospace; font-size: 11px; margin-bottom: -40px; margin-top: 8px; }
h1 { color: #fff; font-family: Inter, sans-serif; font-size: 13px; letter-spacing: 4px; text-transform: uppercase; opacity: 0.6; }
</style>
</head>
<body>
<h1>Synth AI — Series B (Backend Compiled HTML, No Frontend)</h1>
`;

slides.forEach((s, i) => {
  const art = s.artifacts && s.artifacts.html_css_js;
  if (art && art.html && art.html.length > 10) {
    // Scope CSS to avoid conflicts between slides
    const scopeId = `slide-${i}`;
    const scopedCss = (art.css || '').replace(/:root/g, `#${scopeId}`).replace(/body\s*\{/g, `#${scopeId} {`);
    
    page += `<div class="slide-label">Slide ${i+1} — ${s.kit_component} — ${s.intent}</div>\n`;
    page += `<div class="slide-wrapper" id="${scopeId}">\n`;
    page += `<style>${scopedCss}</style>\n`;
    page += art.html + '\n';
    if (art.js) page += `<script>(function(){${art.js}})()</script>\n`;
    page += `</div>\n`;
  } else {
    page += `<div class="slide-label">Slide ${i+1} — ${s.kit_component || '?'} — NO HTML</div>\n`;
    page += `<div class="slide-wrapper" style="background:#111;display:flex;align-items:center;justify-content:center;color:#444;font-family:Inter,sans-serif;">No compiled HTML artifact for this slide</div>\n`;
  }
});

page += `</body></html>`;
fs.writeFileSync('d:/deckpronew/deck_direct.html', page);
console.log(`\nWritten: deck_direct.html (${page.length} chars)`);
