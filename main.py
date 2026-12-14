import csv
import io
import json
from fastapi import FastAPI, UploadFile, File, Form
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from agent import run_compliance_workflow
from database import init_db, save_audit, update_decision, get_recent_audits

app = FastAPI(title="SiteGuard AI — Enterprise Compliance Engine")
app.mount("/static", StaticFiles(directory="."), name="static")
init_db()

with open("sample_data.json", "r") as f:
    DEFAULT_DATA = json.load(f)

class SiteAuditPayload(BaseModel):
    site_data: dict

class DecisionPayload(BaseModel):
    audit_id: int
    decision: str

@app.get("/")
def dashboard():
    return FileResponse("index.html")

@app.get("/sample")
def get_sample():
    return DEFAULT_DATA

@app.get("/history")
def audit_history():
    return get_recent_audits()

@app.get("/sample-csv")
def download_sample_csv():
    content = (
        "emp_id,name,role,checked_in,tbm_signed\n"
        "EMP201,Vikram Rao,Site Engineer,YES,YES\n"
        "EMP202,Manoj Kumar,Scaffolder,YES,YES\n"
        "EMP203,Deepak Sharma,Electrician,YES,NO\n"
        "EMP204,Rajesh Naik,Crane Operator,YES,NO\n"
    )
    return StreamingResponse(
        io.StringIO(content),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=site_daily_log.csv"}
    )

@app.post("/upload-csv")
async def audit_csv(
    site_id: str = Form(...),
    supplier: str = Form(...),
    requested_amount: float = Form(...),
    approved_cap: float = Form(...),
    alert_email: str = Form(""),
    file: UploadFile = File(...)
):
    raw = (await file.read()).decode("utf-8")
    reader = csv.DictReader(io.StringIO(raw))

    checked_in_workers = []
    signed_ids = []

    for row in reader:
        if row.get("checked_in", "").strip().upper() == "YES":
            emp_id = row.get("emp_id", "").strip()
            checked_in_workers.append({
                "emp_id": emp_id,
                "name": row.get("name", "").strip(),
                "role": row.get("role", "").strip()
            })
            if row.get("tbm_signed", "").strip().upper() == "YES":
                signed_ids.append(emp_id)

    site_payload = {
        "site_id": site_id,
        "alert_email": alert_email.strip(),
        "hrms_checked_in_workers": checked_in_workers,
        "tbm_safety_log": {"meeting_type": "TBM", "signed_emp_ids": signed_ids},
        "fsm_budget_request": {
            "request_id": f"FSM-{site_id}",
            "supplier": supplier,
            "requested_amount_inr": requested_amount,
            "approved_cap_inr": approved_cap
        }
    }

    result = run_compliance_workflow(site_payload)
    audit_id = save_audit(
        site_id,
        result["status"],
        result["findings"],
        "AUTO_APPROVED" if result["status"] == "COMPLIANT" else "PENDING_HITL"
    )
    result["audit_id"] = audit_id
    return result

@app.post("/audit")
def trigger_audit(payload: SiteAuditPayload):
    result = run_compliance_workflow(payload.site_data)
    audit_id = save_audit(
        payload.site_data.get("site_id", "UNKNOWN"),
        result["status"],
        result["findings"],
        "AUTO_APPROVED" if result["status"] == "COMPLIANT" else "PENDING_HITL"
    )
    result["audit_id"] = audit_id
    return result

@app.post("/decision")
def record_decision(payload: DecisionPayload):
    update_decision(payload.audit_id, payload.decision)
    return {"ok": True}
