import json
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from agent import run_compliance_workflow

app = FastAPI(title="CHC Agentic ERP & Safety Compliance Workflow")

with open("sample_data.json", "r") as f:
    DEFAULT_DATA = json.load(f)

class SiteAuditPayload(BaseModel):
    site_data: dict

@app.get("/", response_class=HTMLResponse)
def dashboard():
    return """
    <!DOCTYPE html>
    <html>
    <head>
      <title>CHC Agentic Safety & ERP Auditor</title>
      <meta name="viewport" content="width=device-width, initial-scale=1" />
      <style>
        body { font-family: system-ui, sans-serif; background: #0f172a; color: #f8fafc; max-width: 820px; margin: 30px auto; padding: 0 16px; }
        h1 { color: #38bdf8; font-size: 1.5rem; }
        textarea { width: 100%; height: 240px; background: #1e293b; color: #e2e8f0; border: 1px solid #475569; border-radius: 8px; padding: 12px; font-family: monospace; font-size: 0.85rem; }
        button { background: #22c55e; color: #052e16; font-weight: 700; border: none; padding: 12px 20px; border-radius: 8px; cursor: pointer; margin-top: 12px; font-size: 0.95rem; }
        pre { background: #1e293b; border: 1px solid #334155; padding: 16px; border-radius: 8px; white-space: pre-wrap; margin-top: 16px; color: #a7f3d0; }
      </style>
    </head>
    <body>
      <h1>🤖 Autonomous Construction Safety & ERP Compliance Agent</h1>
      <p>Edit the live site payload (HRMS attendance, TBM safety log, FSM budget) and trigger the LangGraph agent:</p>
      <textarea id="payload"></textarea>
      <button onclick="runAgent()">▶ Run Agentic Audit</button>
      <pre id="output">Click "Run Agentic Audit" to execute the multi-agent workflow...</pre>
      <script>
        fetch('/sample').then(r => r.json()).then(d => document.getElementById('payload').value = JSON.stringify(d, null, 2));
        async function runAgent() {
          const out = document.getElementById('output');
          out.textContent = "Running LangGraph compliance nodes...";
          const site_data = JSON.parse(document.getElementById('payload').value);
          const res = await fetch('/audit', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ site_data })
          });
          const result = await res.json();
          out.textContent = JSON.stringify(result, null, 2);
        }
      </script>
    </body>
    </html>
    """

@app.get("/sample")
def get_sample():
    return DEFAULT_DATA

@app.post("/audit")
def trigger_audit(payload: SiteAuditPayload):
    return run_compliance_workflow(payload.site_data)
