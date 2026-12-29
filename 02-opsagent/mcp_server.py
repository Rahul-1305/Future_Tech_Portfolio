"""Read-only MCP tools: mutations are deliberately outside model/tool authority."""
from mcp.server.fastmcp import FastMCP
import store
mcp=FastMCP("OpsAgent incident workspace")
@mcp.tool()
def get_incident(incident_id:str)->dict:
    """Look up a synthetic incident by its identifier."""
    return store.lookup(incident_id) or {"error":"Incident not found"}
@mcp.tool()
def get_runbook(severity:str)->dict:
    """Return the on-call runbook for a priority."""
    steps={"P1":["Page incident commander","Assess blast radius","Escalate for human review"],
           "P2":["Check service health","Assign investigation","Review recent changes"],
           "P3":["Review alerts","Assign investigation","Check delivery metrics"]}
    return {"severity":severity,"steps":steps.get(severity,["Review incident"])}
if __name__=="__main__":mcp.run(transport="stdio")
