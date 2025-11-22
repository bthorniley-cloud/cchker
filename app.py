from fastapi import FastAPI, Request, UploadFile, File, HTTPException, Form
from fastapi.responses import (
    HTMLResponse,
    StreamingResponse,
    PlainTextResponse,
    RedirectResponse,
)
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from fastapi.staticfiles import StaticFiles
from db import init_db, save_run, get_all_runs, get_run_by_id

import csv
import io
import json
from io import StringIO
from datetime import datetime
from typing import List, Dict, Optional
import os

from check_company import get_company_info  # your existing function

# ---------- Setup ----------

app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")

templates = Jinja2Templates(directory="templates")

# Initialise database
init_db()

# ---------- Session / Login setup ----------

USERS = {"admin": {"password": "admin123"}}
app.add_middleware(SessionMiddleware, secret_key="CHANGE_ME_SUPER_SECRET_KEY")

# ---------- Helpers ----------

def require_login(request: Request):
    user = request.session.get("user")
    if not user:
        return RedirectResponse(url="/login", status_code=303)
    return None


def classify_risk(status: str) -> str:
    if not status:
        return "UNKNOWN"
    s = status.lower()
    if any(x in s for x in ["dissolved", "converted-closed", "liquidation"]):
        return "HIGH"
    if any(x in s for x in ["administration", "receivership", "insolvency"]):
        return "WARN"
    if s == "active":
        return "OK"
    return "UNKNOWN"


# ---------- Auth Routes ----------

@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request, "error": None})


@app.post("/login", response_class=HTMLResponse)
async def login_submit(request: Request, username: str = Form(...), password: str = Form(...)):
    user = USERS.get(username)
    if not user or user["password"] != password:
        return templates.TemplateResponse("login.html", {"request": request, "error": "Invalid username or password."})
    request.session["user"] = username
    return RedirectResponse(url="/", status_code=303)


@app.get("/logout")
async def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/login", status_code=303)


# ---------- History CSV Download ----------

@app.get("/history/{entry_id}/download")
async def download_history_csv(request: Request, entry_id: int):
    redirect = require_login(request)
    if redirect:
        return redirect

    entry = get_run_by_id(entry_id)
    if not entry:
        raise HTTPException(status_code=404, detail="History entry not found")

    rows = entry.get("rows", [])
    output = io.StringIO()
    fieldnames = ["company_number", "name", "status", "risk", "address", "date_of_creation", "ch_url"]
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)
    output.seek(0)

    headers = {"Content-Disposition": f'attachment; filename="results_{entry_id}.csv"'}
    return StreamingResponse(output, media_type="text/csv", headers=headers)


# ---------- Main Routes ----------

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    redirect = require_login(request)
    if redirect:
        return redirect
    return templates.TemplateResponse("index.html", {"request": request})


@app.post("/upload", response_class=HTMLResponse)
async def upload_csv(request: Request, file: UploadFile = File(...)):
    redirect = require_login(request)
    if redirect:
        return redirect

    # Read file
    content = await file.read()
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError:
        text = content.decode("latin-1")

    f = StringIO(text)
    reader = csv.DictReader(f)

    if "company_number" not in reader.fieldnames:
        return templates.TemplateResponse("results.html", {"request": request, "error": "CSV must have a 'company_number' column.", "rows": [], "meta": None})

    rows: List[Dict] = []
    for row in reader:
        company_number = (row.get("company_number") or "").strip().zfill(8)
        if not company_number:
            continue

        info = get_company_info(company_number)
        ch_url = f"https://find-and-update.company-information.service.gov.uk/company/{company_number}"

        if info:
            status = info.get("status") or "Unknown"
            risk = classify_risk(status)
            row_data = {
                "company_number": (info.get("company_number") or company_number).zfill(8),
                "name": info.get("company_name") or "",
                "status": status,
                "risk": risk,
                "address": info.get("address") or "",
                "date_of_creation": info.get("date_of_creation") or "-",
                "ch_url": ch_url,
            }
        else:
            row_data = {
                "company_number": company_number,
                "name": "Company not found",
                "status": "",
                "risk": "UNKNOWN",
                "address": "",
                "date_of_creation": "-",
                "ch_url": ch_url,
            }
        rows.append(row_data)

    # Summary
    risk_summary = {r: sum(1 for row in rows if row["risk"] == r) for r in ["OK", "WARN", "HIGH", "UNKNOWN"]}
    timestamp = datetime.now()
    entry = {
        "timestamp": timestamp.isoformat(),
        "timestamp_str": timestamp.strftime("%Y-%m-%d %H:%M"),
        "filename": file.filename or "upload.csv",
        "num_companies": len(rows),
        "risk_summary": risk_summary,
        "rows": rows,
    }

    run_id = save_run(entry)
    entry["id"] = run_id

    return templates.TemplateResponse("results.html", {"request": request, "error": None, "rows": rows, "meta": entry})


@app.get("/download")
async def download_latest(request: Request):
    redirect = require_login(request)
    if redirect:
        return redirect
    runs = get_all_runs()
    if not runs:
        return PlainTextResponse("No results available. Upload a CSV and run a check first.", status_code=400)
    return await download_history_csv(request, runs[0]["id"])


# ---------- History Routes ----------

@app.get("/history", response_class=HTMLResponse)
async def view_history(request: Request, q: Optional[str] = None, page: int = 1, per_page: int = 10):
    redirect = require_login(request)
    if redirect:
        return redirect

    q = (q or "").strip().lower()
    runs = get_all_runs()

    filtered = []
    for item in runs:
        if not q:
            filtered = runs
            break
        if q in (item.get("filename") or "").lower():
            filtered.append(item)
            continue
        rs = item.get("risk_summary", {})
        summary_str = f"OK {rs.get('OK',0)} WARN {rs.get('WARN',0)} HIGH {rs.get('HIGH',0)} UNKNOWN {rs.get('UNKNOWN',0)}".lower()
        if q in summary_str:
            filtered.append(item)
            continue
        for r in item.get("rows", []):
            if q in str(r.get("company_number", "")).lower() or q in (r.get("name") or "").lower():
                filtered.append(item)
                break

    total = len(filtered)
    total_pages = (total + per_page - 1) // per_page if total else 1
    page = max(1, min(page, total_pages))
    start = (page - 1) * per_page
    end = start + per_page

    return templates.TemplateResponse("history.html", {
        "request": request,
        "items": filtered[start:end],
        "page": page,
        "total_pages": total_pages,
        "q": q,
        "has_history": len(runs) > 0
    })


@app.get("/history/{entry_id}", response_class=HTMLResponse)
async def view_history_entry(request: Request, entry_id: int):
    redirect = require_login(request)
    if redirect:
        return redirect

    entry = get_run_by_id(entry_id)
    if not entry:
        raise HTTPException(status_code=404, detail="History entry not found")

    return templates.TemplateResponse("results.html", {"request": request, "rows": entry["rows"], "error": None, "meta": entry})


@app.post("/history/{entry_id}/delete")
async def delete_history_entry(request: Request, entry_id: int):
    redirect = require_login(request)
    if redirect:
        return redirect
    raise HTTPException(status_code=501, detail="Delete functionality not implemented for DB mode yet")


# ---------- Dashboard ----------

@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request: Request):
    redirect = require_login(request)
    if redirect:
        return redirect

    runs = get_all_runs()
    if not runs:
        return templates.TemplateResponse("dashboard.html", {
            "request": request,
            "total_by_risk": {"OK": 0, "WARN": 0, "HIGH": 0, "UNKNOWN": 0},
            "total_by_status": {},
            "all_companies": []
        })

    all_companies = [r for e in runs for r in e.get("rows", [])]
    total_by_risk = {"OK": 0, "WARN": 0, "HIGH": 0, "UNKNOWN": 0}
    total_by_status = {}

    for row in all_companies:
        total_by_risk[row.get("risk", "UNKNOWN")] = total_by_risk.get(row.get("risk", "UNKNOWN"), 0) + 1
        s = row.get("status", "Unknown")
        total_by_status[s] = total_by_status.get(s, 0) + 1

    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "total_by_risk": total_by_risk,
        "total_by_status": total_by_status,
        "all_companies": all_companies
    })
