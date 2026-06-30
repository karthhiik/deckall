import asyncio, json, io, sys
sys.path.insert(0, '.')
from app.services.v4.slide_author import author_slide_html

async def main():
    d = json.load(io.open(r'qa_outputs\_deckdump.json', encoding='utf-8'))
    slides = d['slides']
    docs = []
    for s in slides:
        rt = s.get('render_tokens') or {}
        try:
            html = await author_slide_html(s, rt, page_no=int(s['index']) + 1)
        except Exception as e:
            html = None
            print(f"[{s['index']}] EXC {str(e)[:140]}")
        docs.append((s['index'], s['layout'], html))
        print(f"[{s['index']:2}] {s['layout']:12} -> {'OK ' + str(len(html)) if html else 'FAILED/None'}")
    sections = []
    for idx, layout, html in docs:
        if not html:
            continue
        esc = html.replace('&', '&amp;').replace('"', '&quot;')
        sections.append(
            f'<div style="margin:24px auto;width:1280px"><div style="color:#555;font:12px monospace;margin:4px 0">slide {idx} · {layout}</div>'
            f'<iframe srcdoc="{esc}" width="1280" height="720" style="border:0;border-radius:16px;box-shadow:0 30px 80px rgba(0,0,0,.55)"></iframe></div>'
        )
    viewer = '<!doctype html><html><body style="background:#02030a;margin:0;padding:20px 0">' + ''.join(sections) + '</body></html>'
    io.open(r'qa_outputs\_authored_deck.html', 'w', encoding='utf-8').write(viewer)
    print('wrote qa_outputs/_authored_deck.html  (authored slides:', sum(1 for _, _, h in docs if h), '/', len(docs), ')')

asyncio.run(main())
