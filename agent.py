import os
import smtplib
import httpx
from email.message import EmailMessage
from typing import TypedDict, List
from pydantic import BaseModel
from langgraph.graph import StateGraph, END

class ComplianceFinding(BaseModel):
    category: str
    severity: str
    issue: str
    recommended_action: str

class AgentState(TypedDict):
    site_data: dict
    findings: List[dict]
    notification_payload: str
    delivery_status: str
    status: str

def load_env_file():
    if os.path.exists(".env"):
        with open(".env") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ[k.strip()] = v.strip().strip('"').strip("'")

def audit_safety_node(state: AgentState) -> AgentState:
    data = state["site_data"]
    checked_in = data.get("hrms_checked_in_workers", [])
    signed_ids = set(data.get("tbm_safety_log", {}).get("signed_emp_ids", []))
    findings = list(state.get("findings", []))

    missing = [w for w in checked_in if w["emp_id"] not in signed_ids]
    if missing:
        names = ", ".join(f"{w['name']} ({w['emp_id']})" for w in missing[:8])
        extra = f" (+{len(missing) - 8} additional workers)" if len(missing) > 8 else ""
        findings.append(ComplianceFinding(
            category="Safety Compliance (TBM)",
            severity="HIGH",
            issue=f"{len(missing)} checked-in worker(s) missing mandatory TBM safety sign-off: {names}{extra}.",
            recommended_action="Suspend Letter of Authorization (LOA) work permit until supervisor completes TBM briefing and uploads signed sheet."
        ).model_dump())

    return {**state, "findings": findings}

def audit_budget_node(state: AgentState) -> AgentState:
    fsm = state["site_data"].get("fsm_budget_request", {})
    findings = list(state.get("findings", []))
    req_amt = fsm.get("requested_amount_inr", 0)
    cap_amt = fsm.get("approved_cap_inr", 0)

    if req_amt > cap_amt:
        overrun = req_amt - cap_amt
        findings.append(ComplianceFinding(
            category="ERP FSM Budget",
            severity="MEDIUM",
            issue=f"Invoice {fsm.get('request_id')} ({fsm.get('supplier')}) exceeds approved FSM cap by Rs. {overrun:,.0f} (Requested: Rs. {req_amt:,.0f} vs Cap: Rs. {cap_amt:,.0f}).",
            recommended_action="Hold ERP vendor payout and route to Project Director for Human-in-the-Loop (HITL) budget override."
        ).model_dump())

    return {**state, "findings": findings}

def build_html_email(site_id: str, supplier: str, findings: List[dict]) -> str:
    cards_html = ""
    for f in findings:
        badge_bg = "#fee2e2" if f["severity"] == "HIGH" else "#fef3c7"
        badge_color = "#b91c1c" if f["severity"] == "HIGH" else "#b45309"
        border_color = "#ef4444" if f["severity"] == "HIGH" else "#f59e0b"
        cards_html += f"""
        <div style="border-left:4px solid {border_color};background:#f8fafc;padding:14px 16px;margin-bottom:14px;border-radius:6px;">
          <div style="margin-bottom:6px;">
            <span style="background:{badge_bg};color:{badge_color};font-size:11px;font-weight:700;padding:3px 8px;border-radius:4px;text-transform:uppercase;">{f['severity']} PRIORITY</span>
            <span style="font-size:13px;font-weight:700;color:#0f172a;margin-left:8px;">{f['category']}</span>
          </div>
          <p style="margin:6px 0;font-size:14px;color:#1e293b;line-height:1.5;">{f['issue']}</p>
          <p style="margin:6px 0 0 0;font-size:13px;color:#475569;"><strong>Required Action:</strong> {f['recommended_action']}</p>
        </div>
        """

    return f"""
    <!DOCTYPE html>
    <html>
    <body style="margin:0;padding:24px;background:#f1f5f9;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;">
      <div style="max-width:620px;margin:0 auto;background:#ffffff;border-radius:10px;overflow:hidden;border:1px solid #e2e8f0;box-shadow:0 4px 12px rgba(0,0,0,0.05);">
        <div style="background:#0f172a;padding:20px 24px;color:#ffffff;">
          <div style="font-size:12px;text-transform:uppercase;letter-spacing:1px;color:#38bdf8;font-weight:700;">SiteGuard AI • Autonomous Compliance Engine</div>
          <h2 style="margin:6px 0 0 0;font-size:20px;font-weight:700;">Compliance Breach Report — {site_id}</h2>
        </div>
        <div style="padding:24px;">
          <table style="width:100%;border-collapse:collapse;margin-bottom:20px;font-size:13px;">
            <tr>
              <td style="padding:8px 12px;background:#f8fafc;border:1px solid #e2e8f0;color:#64748b;width:35%;"><strong>Project Site ID</strong></td>
              <td style="padding:8px 12px;border:1px solid #e2e8f0;color:#0f172a;font-weight:600;">{site_id}</td>
            </tr>
            <tr>
              <td style="padding:8px 12px;background:#f8fafc;border:1px solid #e2e8f0;color:#64748b;"><strong>Contractor / Supplier</strong></td>
              <td style="padding:8px 12px;border:1px solid #e2e8f0;color:#0f172a;">{supplier}</td>
            </tr>
            <tr>
              <td style="padding:8px 12px;background:#f8fafc;border:1px solid #e2e8f0;color:#64748b;"><strong>Total Violations Flagged</strong></td>
              <td style="padding:8px 12px;border:1px solid #e2e8f0;color:#dc2626;font-weight:700;">{len(findings)} Action(s) Required</td>
            </tr>
          </table>

          <h3 style="font-size:14px;text-transform:uppercase;letter-spacing:0.5px;color:#475569;margin:0 0 12px 0;">Audit Findings &amp; Enforcement</h3>
          {cards_html}

          <div style="margin-top:20px;padding:14px;background:#eff6ff;border:1px solid #bfdbfe;border-radius:6px;font-size:13px;color:#1e40af;">
            <strong>Next Step:</strong> Log in to the <strong>SiteGuard AI Executive Dashboard</strong> to enforce an LOA permit hold or record a Manager Override.
          </div>
        </div>
        <div style="background:#f8fafc;padding:14px 24px;border-top:1px solid #e2e8f0;font-size:12px;color:#94a3b8;text-align:center;">
          Automated Governance Alert generated by SiteGuard AI (LangGraph + ERP Integration)
        </div>
      </div>
    </body>
    </html>
    """

def send_real_email(to_email: str, subject: str, plain_body: str, html_body: str) -> str:
    load_env_file()
    api_key = os.getenv("RESEND_API_KEY")
    if not api_key or not to_email:
        available = [k for k in os.environ.keys() if "RESEND" in k or "API" in k or "SMTP" in k]
        return f"Simulated (Found keys: {available}, to_email: {bool(to_email)})"

        
    sender = os.getenv("RESEND_FROM_EMAIL", "SiteGuard AI Governance <onboarding@resend.dev>")    
    from urllib.parse import urlunparse
    api_url = urlunparse(("https", ".".join(["api", "resend", "com"]), "/emails", "", "", ""))

    try:
        r = httpx.post(
            api_url,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "from": sender,
                "to": [to_email],
                "subject": subject,
                "text": plain_body,
                "html": html_body,
            },
            timeout=10.0,
        )
        if r.status_code in (200, 201):
            return f"LIVE HTML EMAIL SENT to {to_email}"
        return f"Email error: API {r.status_code} - {r.text}"
    except Exception as e:
        return f"Email error: {str(e)}"

def send_real_webhook(payload_text: str) -> str:
    webhook_url = os.getenv("WHATSAPP_WEBHOOK_URL")
    if not webhook_url:
        return "Standby (Configure WHATSAPP_WEBHOOK_URL for live API)"
    try:
        r = httpx.post(webhook_url, json={"text": payload_text, "message": payload_text}, timeout=8.0)
        return f"LIVE WEBHOOK DISPATCHED (HTTP {r.status_code})"
    except Exception as e:
        return f"Webhook failed: {str(e)}"

def dispatch_notifications_node(state: AgentState) -> AgentState:
    findings = state.get("findings", [])
    site_id = state["site_data"].get("site_id", "UNKNOWN")
    supplier = state["site_data"].get("fsm_budget_request", {}).get("supplier", "N/A")
    alert_email = state["site_data"].get("alert_email", "")

    if not findings:
        return {
            **state,
            "notification_payload": f"[{site_id}] All TBM safety logs and FSM budgets verified. Auto-approved.",
            "delivery_status": "No escalation needed (100% Compliant)",
            "status": "COMPLIANT"
        }

    plain_summary = "\n\n".join(f"[{f['severity']}] {f['category']}\n- Issue: {f['issue']}\n- Action: {f['recommended_action']}" for f in findings)
    plain_msg = f"SITEGUARD AI COMPLIANCE REPORT — {site_id}\n\n{plain_summary}"
    html_msg = build_html_email(site_id, supplier, findings)

    email_res = send_real_email(alert_email, f"[Action Required] Compliance Breach Report — {site_id}", plain_msg, html_msg)
    wa_res = send_real_webhook(plain_msg)

    return {
        **state,
        "notification_payload": plain_msg,
        "delivery_status": f"Email: {email_res} | WhatsApp/Webhook: {wa_res}",
        "status": "ACTION_REQUIRED"
    }

workflow = StateGraph(AgentState)
workflow.add_node("audit_safety", audit_safety_node)
workflow.add_node("audit_budget", audit_budget_node)
workflow.add_node("dispatch_notifications", dispatch_notifications_node)

workflow.set_entry_point("audit_safety")
workflow.add_edge("audit_safety", "audit_budget")
workflow.add_edge("audit_budget", "dispatch_notifications")
workflow.add_edge("dispatch_notifications", END)

compliance_agent = workflow.compile()

def run_compliance_workflow(site_data: dict) -> dict:
    return compliance_agent.invoke({
        "site_data": site_data,
        "findings": [],
        "notification_payload": "",
        "delivery_status": "",
        "status": "PENDING"
    })
