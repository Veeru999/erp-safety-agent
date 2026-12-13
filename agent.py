import os
import json
import httpx
from typing import TypedDict, List
from pydantic import BaseModel
from langgraph.graph import StateGraph, END

# 1. Structured Guardrail Schema (Prevents Hallucinations)
class ComplianceFinding(BaseModel):
    category: str
    severity: str
    issue: str
    recommended_action: str

class AgentState(TypedDict):
    site_data: dict
    findings: List[dict]
    notification_payload: str
    status: str

# 2. Node 1: Cross-check HRMS Check-Ins vs. TBM Safety Sign-offs
def audit_safety_node(state: AgentState) -> AgentState:
    data = state["site_data"]
    checked_in = data.get("hrms_checked_in_workers", [])
    signed_ids = set(data.get("tbm_safety_log", {}).get("signed_emp_ids", []))
    findings = list(state.get("findings", []))

    missing_workers = [w for w in checked_in if w["emp_id"] not in signed_ids]
    if missing_workers:
        names = ", ".join(f"{w['name']} ({w['emp_id']})" for w in missing_workers)
        finding = ComplianceFinding(
            category="Safety Compliance (TBM)",
            severity="HIGH",
            issue=f"{len(missing_workers)} worker(s) checked in on-site without TBM sign-off: {names}.",
            recommended_action="Hold work permit (LOA) until supervisor completes TBM briefing & uploads signed sheet to S3."
        )
        findings.append(finding.model_dump())

    return {**state, "findings": findings}

# 3. Node 2: Validate Supplier Request against FSM Budget Cap
def audit_budget_node(state: AgentState) -> AgentState:
    fsm = state["site_data"].get("fsm_budget_request", {})
    findings = list(state.get("findings", []))

    req_amt = fsm.get("requested_amount_inr", 0)
    cap_amt = fsm.get("approved_cap_inr", 0)

    if req_amt > cap_amt:
        overrun = req_amt - cap_amt
        finding = ComplianceFinding(
            category="ERP FSM Budget",
            severity="MEDIUM",
            issue=f"Request {fsm.get('request_id')} ({fsm.get('supplier')}) exceeds FSM cap by ₹{overrun:,}.",
            recommended_action="Route to Project Manager for Human-in-the-Loop (HITL) approval before payout."
        )
        findings.append(finding.model_dump())

    return {**state, "findings": findings}

# 4. Node 3: Generate Dynamic WhatsApp / Email Alert (Uses Groq/OpenAI if key set, else deterministic template)
def dispatch_notifications_node(state: AgentState) -> AgentState:
    findings = state.get("findings", [])
    site_id = state["site_data"].get("site_id", "UNKNOWN")

    if not findings:
        return {
            **state,
            "notification_payload": f"[{site_id}] All TBM safety logs and FSM budgets verified. Auto-approved.",
            "status": "COMPLIANT"
        }

    api_key = os.getenv("GROQ_API_KEY")
    summary_text = "\n".join(f"- [{f['severity']}] {f['category']}: {f['issue']} -> {f['recommended_action']}" for f in findings)

    # Optional LLM formatting via free Groq API
    if api_key:
        try:
            resp = httpx.post(
                "https://groq.com",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": "llama-3.1-8b-instant",
                    "messages": [
                        {"role": "system", "content": "Format these verified ERP compliance findings into a concise WhatsApp alert for a site engineer."},
                        {"role": "user", "content": f"Site: {site_id}\n{summary_text}"}
                    ]
                },
                timeout=10.0
            )
            if resp.status_code == 200:
                msg = resp.json()["choices"][0]["message"]["content"]
                return {**state, "notification_payload": msg, "status": "ACTION_REQUIRED"}
        except Exception:
            pass

    # Deterministic fallback template
    msg = f"⚠️ *CHC Compliance Alert ({site_id})*\n\n{summary_text}\n\nReply *APPROVE* or upload updated sheet."
    return {**state, "notification_payload": msg, "status": "ACTION_REQUIRED"}

# 5. Build & Compile LangGraph State Machine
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
    initial_state: AgentState = {
        "site_data": site_data,
        "findings": [],
        "notification_payload": "",
        "status": "PENDING"
    }
    return compliance_agent.invoke(initial_state)
