"""Static import-graph audit: what's WIRED (reachable from the API/CLI entry
points) vs ORPHANED, across the whole `app` package. AST-based, so it catches
imports declared inside functions too. Deterministic."""
import ast, os, sys
from collections import deque

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app")
PKG_PREFIX = "app"

# module name -> file path
mod_to_file = {}
file_to_mod = {}

def mod_name(path):
    rel = os.path.relpath(path, os.path.dirname(ROOT))
    rel = rel[:-3] if rel.endswith(".py") else rel
    parts = rel.split(os.sep)
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)

for dirpath, _, files in os.walk(ROOT):
    if "__pycache__" in dirpath:
        continue
    for f in files:
        if f.endswith(".py"):
            p = os.path.join(dirpath, f)
            m = mod_name(p)
            mod_to_file[m] = p
            file_to_mod[p] = m

def resolve_relative(cur_mod, node):
    # Absolute import (level 0): module is already the full path.
    if not node.level:
        return node.module or ""
    # Relative import: strip `level` components from the current package.
    base = cur_mod.split(".")
    base = base[: len(base) - node.level] if node.level <= len(base) else []
    if node.module:
        base = base + node.module.split(".")
    return ".".join(base)

# build edges: module -> set(modules it imports, within app)
mods_sorted = sorted(mod_to_file, key=len, reverse=True)
def match_module(t):
    if t in mod_to_file:
        return t
    for M in mods_sorted:
        if t.startswith(M + "."):
            return M
    return None

edges = {m: set() for m in mod_to_file}
parse_fail = []
for m, p in mod_to_file.items():
    try:
        tree = ast.parse(open(p, encoding="utf-8").read(), p)
    except Exception as e:
        parse_fail.append(m)
        continue
    for node in ast.walk(tree):
        targets = []
        if isinstance(node, ast.Import):
            for a in node.names:
                targets.append(a.name)
        elif isinstance(node, ast.ImportFrom):
            full = resolve_relative(m, node)
            if full:
                for a in node.names:
                    targets.append(full + "." + a.name)
                targets.append(full)
        for t in targets:
            if not t or not t.startswith(PKG_PREFIX):
                continue
            M = match_module(t)
            if M and M != m:
                edges[m].add(M)
print(f"DEBUG parse failures: {len(parse_fail)} {parse_fail[:5]}")

# ENTRY POINTS = HTTP routers + Celery workers + app/pipeline surfaces + CLIs
roots = set()
for m in mod_to_file:
    if m.startswith("app.routers") or m.startswith("app.api.routes") or m.startswith("app.tasks"):
        roots.add(m)
    if m in ("app.main", "app.app", "app.server", "app.asgi", "app.worker",
             "app.services.unified_pipeline", "app.services.verification.pipeline"):
        roots.add(m)
# also anything that looks like a FastAPI app / router / Celery task / CLI entry
for m, p in mod_to_file.items():
    try:
        src = open(p, encoding="utf-8").read()
    except Exception:
        continue
    if any(tok in src for tok in ("FastAPI(", "APIRouter(", "celery_app.task", "@shared_task", "Celery(")):
        roots.add(m)

total_edges = sum(len(v) for v in edges.values())
print(f"DEBUG total edges: {total_edges}")
# who imports content_pipeline?
rev = [m for m in edges if any("content_pipeline" in d for d in edges[m])]
print(f"DEBUG importers of content_pipeline: {rev[:10]}")
# sample a router's edges
sample = next((m for m in mod_to_file if m.startswith("app.routers")), None)
print(f"DEBUG sample router: {sample} -> {sorted(edges.get(sample, []))[:8]}")
print(f"DEBUG roots sample: {sorted(roots)[:8]}")

# BFS reachability
reachable = set()
q = deque(roots)
while q:
    cur = q.popleft()
    if cur in reachable:
        continue
    reachable.add(cur)
    for dep in edges.get(cur, ()):
        if dep not in reachable:
            q.append(dep)

# Focus report on app/services/v4
def is_v4(m):
    return m.startswith("app.services.v4")

v4_mods = sorted(m for m in mod_to_file if is_v4(m))
wired = [m for m in v4_mods if m in reachable]
orphan = [m for m in v4_mods if m not in reachable]

print(f"ENTRY ROOTS: {len(roots)} (routers + app surfaces)")
print(f"TOTAL app modules: {len(mod_to_file)} | reachable: {len(reachable)}")
print(f"v4 modules: {len(v4_mods)} | WIRED: {len(wired)} | ORPHANED: {len(orphan)}")

with open("_orphaned.txt", "w", encoding="utf-8") as fh:
    fh.write(f"ORPHANED v4 modules: {len(orphan)}\n\n")
    for m in orphan:
        fh.write(m.replace("app.services.v4.", "") + "\n")
with open("_wired.txt", "w", encoding="utf-8") as fh:
    fh.write(f"WIRED v4 modules: {len(wired)}\n\n")
    for m in wired:
        fh.write(m.replace("app.services.v4.", "") + "\n")
print("wrote _orphaned.txt and _wired.txt")
from collections import Counter
def area(m):
    s = m.replace("app.services.v4.", "")
    return s.split(".")[0] if "." in s else "(root)"
wc = Counter(area(m) for m in wired)
oc = Counter(area(m) for m in orphan)
for a in sorted(set(list(wc) + list(oc))):
    print(f"  {a:<22} wired={wc.get(a,0):<3} orphan={oc.get(a,0)}")
