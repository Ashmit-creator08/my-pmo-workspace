"""One-shot live API evaluation helpers for Prompt 24 (sample data only)."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

from supabase import create_client

ROOT = Path(__file__).resolve().parents[2]
SAMPLES = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "samples"


def _load_fe_env() -> dict[str, str]:
    env: dict[str, str] = {}
    path = ROOT / "frontend" / ".env"
    if not path.exists():
        return env
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        env[key] = value
    return env


def _pick_base() -> str:
    for base in ("http://127.0.0.1:8006", "http://127.0.0.1:8000"):
        try:
            with urllib.request.urlopen(f"{base}/api/health", timeout=5) as resp:
                body = resp.read().decode()
                print("HEALTH", base, body[:240])
                return base
        except Exception as exc:  # noqa: BLE001
            print("HEALTH_FAIL", base, exc)
    raise SystemExit("no api")


def main() -> None:
    fe = _load_fe_env()
    email = (os.environ.get("EVAL_USER_EMAIL") or "").strip()
    password = (os.environ.get("EVAL_USER_PASSWORD") or "").strip()
    if not email or not password:
        raise SystemExit(
            "Set EVAL_USER_EMAIL and EVAL_USER_PASSWORD in the environment "
            "(do not hardcode credentials in the repo).",
        )
    url = fe.get("VITE_SUPABASE_URL") or os.environ.get("SUPABASE_URL")
    anon_key = fe.get("VITE_SUPABASE_ANON_KEY") or os.environ.get("SUPABASE_ANON_KEY")
    if not url or not anon_key:
        raise SystemExit(
            "Need VITE_SUPABASE_URL + VITE_SUPABASE_ANON_KEY (frontend/.env) "
            "or SUPABASE_URL + SUPABASE_ANON_KEY.",
        )
    anon = create_client(url, anon_key)
    auth = anon.auth.sign_in_with_password(
        {"email": email, "password": password},
    )
    token = auth.session.access_token
    print("AUTH", bool(token))
    base = _pick_base()

    def call(
        method: str,
        path: str,
        body: object | None = None,
        *,
        raw: bool = False,
        headers: dict[str, str] | None = None,
    ):
        data = None
        hdr = {
            "Authorization": f"Bearer {token}",
            "Origin": "http://127.0.0.1:5173",
        }
        if body is not None and not raw:
            data = json.dumps(body).encode()
            hdr["Content-Type"] = "application/json"
        elif body is not None and raw:
            data = body  # type: ignore[assignment]
        if headers:
            hdr.update(headers)
        req = urllib.request.Request(
            f"{base}{path}",
            data=data,
            method=method,
            headers=hdr,
        )
        try:
            with urllib.request.urlopen(req, timeout=90) as resp:
                rawb = resp.read()
                ctype = resp.headers.get("content-type", "")
                if raw or ctype.startswith("application/pdf"):
                    return resp.status, rawb
                return resp.status, rawb.decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read().decode("utf-8", "replace")
        except Exception as exc:  # noqa: BLE001
            return "ERR", str(exc)

    def note(case_id: str, status: str, detail: object) -> None:
        print(f"{case_id}\t{status}\t{str(detail)[:180]}")

    st, body = call("GET", "/api/me")
    note("P1-AUTH-03", "PASS" if st == 200 else "FAIL", st)

    try:
        urllib.request.urlopen(
            urllib.request.Request(
                f"{base}/api/me",
                headers={"Authorization": "Bearer bad"},
            ),
            timeout=10,
        )
        note("P1-AUTH-04", "FAIL", "accepted")
    except urllib.error.HTTPError as exc:
        note("P1-AUTH-04", "PASS" if exc.code == 401 else "FAIL", exc.code)

    st, body = call(
        "POST",
        "/api/projects",
        {
            "name": "Eval Alpha",
            "client": "Eval",
            "status": "active",
            "health": "amber",
        },
    )
    note("P2-01", "PASS" if st in (200, 201) else "FAIL", st)
    assert isinstance(body, str)
    pid = re.search(r'"id"\s*:\s*"([^"]+)"', body).group(1)

    st, body = call(
        "POST",
        "/api/projects",
        {
            "name": "Eval Beta",
            "client": "Eval",
            "status": "active",
            "health": "green",
        },
    )
    note("P2-03a", "PASS" if st in (200, 201) else "FAIL", st)

    st, body = call("GET", "/api/projects")
    note(
        "P2-03",
        "PASS"
        if st == 200 and "Eval Alpha" in body and "Eval Beta" in body
        else "FAIL",
        st,
    )

    st, body = call(
        "POST",
        "/api/tasks",
        {
            "project_id": "00000000-0000-0000-0000-000000000099",
            "title": "x",
            "priority": "high",
            "status": "todo",
        },
    )
    note("P2-05", "PASS" if st in (403, 404) else "FAIL", st)

    st, body = call("GET", f"/api/dashboard?project_id={pid}")
    note("P2-D-03", "PASS" if st == 200 else "FAIL", st)

    st, body = call(
        "POST",
        "/api/tasks",
        {
            "project_id": pid,
            "title": "Eval overdue",
            "priority": "high",
            "status": "todo",
            "due_date": "2020-01-01",
        },
    )
    note("P3-01", "PASS" if st in (200, 201) else "FAIL", st)

    st, body = call(
        "POST",
        "/api/raid",
        {
            "project_id": pid,
            "raid_type": "risk",
            "title": "Eval critical",
            "severity": "critical",
            "status": "open",
        },
    )
    note("P3-05", "PASS" if st in (200, 201) else "FAIL", st)

    st, body = call("GET", f"/api/dashboard?project_id={pid}")
    dash = json.loads(body) if st == 200 else {}
    overdue = (dash.get("tasks") or {}).get("overdue_count")
    crit = (dash.get("raid") or {}).get("critical_open_count")
    if crit is None:
        crit = (dash.get("raid") or {}).get("critical_count")
    note(
        "P3-08",
        "PASS" if overdue is not None and crit is not None else "FAIL",
        f"overdue={overdue} crit={crit}",
    )

    ok = True
    for record_type in ("sop", "gap", "lesson", "rca", "capa", "improvement"):
        st, _ = call(
            "POST",
            "/api/process",
            {
                "project_id": pid,
                "record_type": record_type,
                "title": f"Eval {record_type}",
                "status": "open",
            },
        )
        if st not in (200, 201):
            ok = False
            print("PROCESS_FAIL", record_type, st)
    note("P4-01", "PASS" if ok else "FAIL", "all types")

    st, body = call(
        "POST",
        "/api/pos",
        {
            "project_id": pid,
            "po_number": "PO-EVAL-USD",
            "value": "1000",
            "currency": "USD",
            "status": "issued",
        },
    )
    po_usd = re.search(r'"id"\s*:\s*"([^"]+)"', body).group(1)
    call(
        "POST",
        "/api/pos",
        {
            "project_id": pid,
            "po_number": "PO-EVAL-INR",
            "value": "50000",
            "currency": "INR",
            "status": "issued",
        },
    )
    st, body = call("GET", f"/api/pos/summary?project_id={pid}")
    summary = json.loads(body)
    currencies = sorted({row.get("currency") for row in summary.get("by_currency", [])})
    note(
        "P5-03",
        "PASS" if "USD" in currencies and "INR" in currencies else "FAIL",
        currencies,
    )

    call(
        "POST",
        "/api/invoices",
        {
            "project_id": pid,
            "po_id": po_usd,
            "invoice_number": "INV-DUP",
            "amount": "10",
            "currency": "USD",
            "status": "raised",
        },
    )
    st2, _ = call(
        "POST",
        "/api/invoices",
        {
            "project_id": pid,
            "po_id": po_usd,
            "invoice_number": "INV-DUP",
            "amount": "10",
            "currency": "USD",
            "status": "raised",
        },
    )
    note("P5-04", "PASS" if st2 in (409, 422) else "FAIL", st2)

    sample = (SAMPLES / "sow_alpha.txt").read_bytes()
    boundary = "----evalboundary"
    payload = (
        (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="project_id"\r\n\r\n{pid}\r\n'
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="category"\r\n\r\nsow\r\n'
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; '
            f'filename="sow_alpha.txt"\r\n'
            f"Content-Type: text/plain\r\n\r\n"
        ).encode()
        + sample
        + f"\r\n--{boundary}--\r\n".encode()
    )
    st, body = call(
        "POST",
        "/api/documents/upload",
        payload,
        raw=True,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    note("P6-01", "PASS" if st in (200, 201) else "FAIL", f"{st} {str(body)[:120]}")

    payload_exe = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="project_id"\r\n\r\n{pid}\r\n'
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="category"\r\n\r\nother\r\n'
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="bad.exe"\r\n'
        f"Content-Type: application/octet-stream\r\n\r\n"
        f"MZ\r\n--{boundary}--\r\n"
    ).encode()
    st, body = call(
        "POST",
        "/api/documents/upload",
        payload_exe,
        raw=True,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    note("P6-03", "PASS" if st in (400, 415, 422) else "FAIL", st)

    st, body = call(
        "POST",
        "/api/knowledge/search",
        {"project_id": pid, "query": "go-live", "k": 5},
    )
    note("P8-R-live", "PASS" if st == 200 else "FAIL", f"{st} {str(body)[:140]}")

    st, body = call(
        "POST",
        "/api/copilot/ask",
        {
            "message": "What is project health?",
            "project_id": pid,
            "scope": "project",
        },
    )
    note("P9-live", "PASS" if st == 200 else "FAIL", f"{st} {str(body)[:140]}")

    st, body = call(
        "POST",
        "/api/reports/generate",
        {
            "report_type": "weekly",
            "project_id": pid,
            "period_start": "2026-03-01",
            "period_end": "2026-03-07",
        },
    )
    note("P10-01-live", "PASS" if st in (200, 201) else "FAIL", st)
    if isinstance(body, str) and st in (200, 201):
        rid = re.search(r'"id"\s*:\s*"([^"]+)"', body).group(1)
        st, pdf = call("GET", f"/api/reports/{rid}/pdf")
        ok_pdf = (
            st == 200
            and isinstance(pdf, (bytes, bytearray))
            and pdf[:4] == b"%PDF"
        )
        note(
            "P10-P-01-live",
            "PASS" if ok_pdf else "FAIL",
            f"{st} bytes={len(pdf) if isinstance(pdf, (bytes, bytearray)) else type(pdf)}",
        )

    print("DONE")


if __name__ == "__main__":
    main()
