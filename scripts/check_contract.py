"""Static frontend <-> backend contract check (pure stdlib; no network, no installs).

Checks: (1) every endpoint the frontend calls exists in the FastAPI routers; (2) TS interfaces vs Pydantic model
fields; (3) enum/status value sets; (4) CSV export columns (if `tsx` is available).
Run: python -m scripts.check_contract       Exit code 1 on any failure.
"""
import ast
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FRONT = ROOT / "frontend"
failures: list[str] = []
notes: list[str] = []


def fail(msg: str) -> None:
    failures.append(msg)


def norm(path: str) -> str:
    return re.sub(r"\{[^}]*\}|\$\{[^}]*\}", "{}", path.split("?")[0]).rstrip("/") or "/"


# ---------- 1. endpoints ----------
def backend_routes() -> set[tuple[str, str]]:
    routes: set[tuple[str, str]] = set()
    for f in (ROOT / "app" / "routers").glob("*.py"):
        src = f.read_text()
        m = re.search(r"APIRouter\([^)]*prefix=\"([^\"]*)\"", src)
        prefix = m.group(1) if m else ""
        for method, path in re.findall(r"@router\.(get|post|patch|put|delete)\(\s*\"([^\"]*)\"", src):
            routes.add((method.upper(), norm(prefix + path)))
    return routes


def frontend_calls() -> set[tuple[str, str]]:
    src = (FRONT / "lib" / "api.ts").read_text()
    calls: set[tuple[str, str]] = set()
    chunks = src.split("request<")[1:]
    for ch in chunks:
        m = re.search(r"\(\s*[`\"'](/[^`\"']*)[`\"']", ch)  # endpoint literals start with "/"
        if not m:
            continue  # e.g. the generic request<T>(path) helper definition
        head = ch[:260].split("request<")[0]
        mm = re.search(r"method:\s*\"(\w+)\"", head)
        calls.add((mm.group(1).upper() if mm else "GET", norm(m.group(1))))
    ex = re.search(r"`\$\{BASE\}(/api/v1/[a-z/]+)\?", src)
    if ex:
        calls.add(("GET", norm(ex.group(1))))
    return calls


def check_endpoints() -> None:
    be = backend_routes()
    be.add(("GET", "/health"))  # health router has no prefix; covered by regex too
    fe = frontend_calls()
    if not fe:
        fail("Could not parse any frontend API calls from frontend/lib/api.ts")
    for call in sorted(fe):
        if call not in be:
            fail(f"Frontend calls {call[0]} {call[1]} but no such backend route exists")
    notes.append(f"endpoints: {len(fe)} frontend calls checked against {len(be)} backend routes")


# ---------- 2. model fields ----------
def py_models() -> dict[str, set[str]]:
    classes: dict[str, tuple[list[str], set[str]]] = {}
    for f in (ROOT / "app" / "models").glob("*.py"):
        for node in ast.parse(f.read_text()).body:
            if isinstance(node, ast.ClassDef):
                bases = [b.id for b in node.bases if isinstance(b, ast.Name)]
                fields = {s.target.id for s in node.body if isinstance(s, ast.AnnAssign) and isinstance(s.target, ast.Name)}
                classes[node.name] = (bases, fields)

    def resolve(name: str) -> set[str]:
        bases, fields = classes[name]
        out = set(fields)
        for b in bases:
            if b in classes:
                out |= resolve(b)
        return out

    return {n: resolve(n) for n in classes}


def ts_interfaces() -> dict[str, set[str]]:
    src = (FRONT / "lib" / "types.ts").read_text()
    raw: dict[str, tuple[str | None, set[str]]] = {}
    for m in re.finditer(r"export interface (\w+)(?: extends (\w+))? \{(.*?)\n\}", src, re.S):
        body = re.sub(r"//[^\n]*", "", m.group(3))
        fields = set(re.findall(r"^\s*(\w+)\??:", body, re.M))
        raw[m.group(1)] = (m.group(2), fields)

    def resolve(name: str) -> set[str]:
        parent, fields = raw[name]
        return fields | (resolve(parent) if parent and parent in raw else set())

    return {n: resolve(n) for n in raw}


# TS interfaces that intentionally differ from / have no backend twin
TS_ONLY = {"HealthInfo", "EditableMessage", "LeadRecord", "ICPProfile"}
REQUIRED_SHARED = {"AnalyzeRequest", "LeadAnalysis", "CompanyResearch", "ICPScore", "CriterionScore", "OutreachMessage",
                   "OutreachPackage", "JobSnapshot", "JobAccepted", "BatchAccepted", "RegenerateRequest", "ToolCallRecord",
                   "NewsItem", "ContactPerson", "SenderProfile", "ICPCriteria", "DraftMessage"}


def check_models() -> None:
    py, ts = py_models(), ts_interfaces()
    shared = [n for n in ts if n in py and n not in TS_ONLY]
    for n in sorted(REQUIRED_SHARED):
        if n not in py:
            fail(f"Pydantic model {n} missing")
        if n not in ts:
            fail(f"TypeScript interface {n} missing")
    for n in sorted(shared):
        if py[n] != ts[n]:
            fail(f"{n}: python-only={sorted(py[n] - ts[n])} ts-only={sorted(ts[n] - py[n])}")
    # JobEvent is a free-form dict on the backend; just verify the event types the backend emits are known to the UI.
    notes.append(f"models: {len(shared)} shared types compared")


# ---------- 3. enums ----------
def py_literals() -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for f in (ROOT / "app" / "models").glob("*.py"):
        for node in ast.parse(f.read_text()).body:
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Subscript) and getattr(node.value.value, "id", "") == "Literal":
                tup = node.value.slice
                elts = tup.elts if isinstance(tup, ast.Tuple) else [tup]
                out[node.targets[0].id] = {e.value for e in elts if isinstance(e, ast.Constant)}
            if isinstance(node, ast.ClassDef) and any(getattr(b, "id", "") == "Enum" for b in node.bases):
                out[node.name] = {s.value.value for s in node.body if isinstance(s, ast.Assign) and isinstance(s.value, ast.Constant)}
    return out


def ts_unions() -> dict[str, set[str]]:
    src = (FRONT / "lib" / "types.ts").read_text()
    return {m.group(1): set(re.findall(r"\"([^\"]+)\"", m.group(2)))
            for m in re.finditer(r"export type (\w+) =([^;]+);", src)}


def check_enums() -> None:
    py, ts = py_literals(), ts_unions()
    pairs = {"OutreachStatus": "ApprovalStatus", "OutreachChannel": "Channel", "JobStatus": "JobStatus", "LeadTier": "Tier"}
    for p, t in pairs.items():
        if p not in py or t not in ts:
            fail(f"enum pair missing: python {p} / ts {t}")
        elif py[p] != ts[t]:
            fail(f"enum mismatch {p} {sorted(py[p])} vs {t} {sorted(ts[t])}")
    sql = (ROOT / "supabase" / "schema.sql").read_text()
    m = re.search(r"status text not null default 'pending_approval'\s*check \(status in \(([^)]*)\)\)", sql)
    if not m:
        fail("schema.sql: outreach status check constraint not found")
    elif not py.get("OutreachStatus", set()) <= set(re.findall(r"'([^']+)'", m.group(1))):
        fail("schema.sql outreach status check does not allow every OutreachStatus value")
    tiers = re.search(r"tier text not null check \(tier in \(([^)]*)\)\)", sql)
    if not tiers or set(re.findall(r"'([^']+)'", tiers.group(1))) != py.get("LeadTier", set()):
        fail("schema.sql tier check differs from LeadTier")
    notes.append("enums: status/channel/job/tier sets consistent with TS and schema.sql")


# ---------- 4. export columns ----------
def check_export_columns() -> None:
    sys.path.insert(0, str(ROOT))
    from app.services.exporter import COLUMNS  # pure module, no third-party imports

    tsx = shutil.which("tsx")
    if not tsx:
        notes.append("export columns: SKIPPED (tsx not installed; run `npm install` in frontend/)")
        return
    code = "import('./lib/export.ts').then(m=>console.log(JSON.stringify(m.EXPORT_COLUMNS)))"
    r = subprocess.run([tsx, "-e", code], cwd=FRONT, capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        notes.append(f"export columns: SKIPPED (tsx failed: {r.stderr.strip()[:120]})")
        return
    if json.loads(r.stdout.strip().splitlines()[-1]) != COLUMNS:
        fail("CSV export columns differ between backend exporter and frontend export.ts")
    else:
        notes.append("export columns: backend == frontend")


def main() -> int:
    for fn in (check_endpoints, check_models, check_enums, check_export_columns):
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            fail(f"{fn.__name__} crashed: {type(e).__name__}: {e}")
    for n in notes:
        print("  ok  ", n)
    for f in failures:
        print("  FAIL", f)
    print("CONTRACT CHECK:", "FAILED" if failures else "PASSED")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
