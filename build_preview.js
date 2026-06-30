const fs = require('fs');
const data = JSON.parse(fs.readFileSync('d:/deckpronew/compiled.json', 'utf8'));
const slides = data.compiled_slides || [];
console.log('Slides:', slides.length);

let html = `<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Synth AI - Series B Deck</title>
<style>
body { margin:0; background:#000; font-family:Inter,sans-serif; display:flex; flex-direction:column; align-items:center; gap:40px; padding:40px 0; }
.slide-frame { border:none; border-radius:8px; box-shadow:0 20px 60px rgba(0,0,0,0.5); }
.slide-label { color:#666; font-size:11px; margin-top:-30px; margin-bottom:10px; font-family:monospace; }
</style></head><body>
<h1 style="color:#fff;font-size:14px;letter-spacing:3px;text-transform:uppercase;margin:20px 0;">SYNTH AI — SERIES B DECK (Backend Compiled HTML)</h1>
`;

slides.forEach((s, i) => {
  const art = s.artifacts && s.artifacts.html_css_js;
  if (art && art.html) {
    const srcdoc = `<!DOCTYPE html><html><head><meta charset="utf-8"><style>${art.css || ''}</style></head><body>${art.html}${art.js ? '<script>'+art.js+'<\/script>' : ''}</body></html>`;
    // Use base64 encoding to avoid attribute escaping issues
    const b64 = Buffer.from(srcdoc).toString('base64');
    html += `<div class="slide-label">Slide ${i+1} — ${s.kit_component || 'unknown'} — ${s.intent || ''}</div>\n`;
    html += `<iframe class="slide-frame" src="data:text/html;base64,${b64}" width="960" height="540"></iframe>\n`;
  } else {
    html += `<div style="width:960px;height:540px;background:#111;color:#fff;display:flex;align-items:center;justify-content:center;border-radius:8px;font-size:14px;">Slide ${i+1} — No compiled HTML artifact</div>\n`;
  }
});

html += `</body></html>`;
fs.writeFileSync('d:/deckpronew/deck_preview.html', html);
console.log('Written: deck_preview.html (' + html.length + ' chars)');
