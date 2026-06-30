import requests, time
PID = "6a3fbe171d9fca720ccf7262"
for _ in range(40):
    d = requests.get(f"http://localhost:8003/api/v4/projects/{PID}/slides", timeout=30).json()
    proj = d.get("project") or {}
    if proj.get("generation_state") == "completed":
        break
    time.sleep(5)
dt = proj.get("design_tokens") or {}
print("state:", proj.get("generation_state"))
print("design fonts:", dt.get("fonts"))
print("design palette.accent:", (dt.get("palette") or {}).get("accent"), "bg:", (dt.get("palette") or {}).get("background"))
print("visual_direction:", dt.get("visual_direction"))
for s in (d.get("slides") or []):
    rt = s.get("render_tokens") or {}
    typ = rt.get("typography") or {}
    pal = rt.get("palette") or {}
    cl = (s.get("layout_params") or {}).get("constraint_layout") or {}
    rf = cl.get("role_frames") or cl.get("frames") or {}
    print(f"[{s.get('index'):2}] {s.get('layout'):12} accent={pal.get('accent'):8} head={str(typ.get('heading_font')):16} frame={bool(rf.get('headline'))}")
