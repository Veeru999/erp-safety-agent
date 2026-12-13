# Autonomous Construction Safety (TBM/MTBM) & ERP Compliance Agent

An end-to-end **Agentic AI Workflow** built with **Python, LangGraph, FastAPI, and Pydantic** that autonomously audits daily construction site safety logs (TBM/MTBM/LOA) against HRMS attendance check-ins and validates supplier invoices against ERP FSM budget caps.

## Architecture & Workflow
1. **Safety Compliance Node:** Cross-checks HRMS check-in records against signed TBM sheets stored in AWS S3 / Shared Path.
2. **ERP FSM Budget Node:** Flags supplier requests exceeding approved budget thresholds for Human-in-the-Loop (HITL) approval.
3. **Notification Dispatch Node:** Generates structured, dynamic WhatsApp/Email escalation alerts using Pydantic guardrails and LLM formatting.

## Run Locally or on Render
```bash
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000
```
