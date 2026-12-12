"""Optional local stdio adapter. No database or publisher credentials."""
import os
import httpx
from mcp.server.fastmcp import FastMCP

mcp=FastMCP("Knowledge Commons")


def call(path,data=None,params=None):
    client_key=os.environ.get("COMMONS_MCP_KEY")
    if not client_key:
        raise ValueError("COMMONS_MCP_KEY가 필요합니다.")
    response=httpx.request("POST" if data is not None else "GET",
        "http://127.0.0.1:8765/api/"+path,params=params,json=data,
        headers={"Authorization":"Bearer "+client_key,"X-Commons":"1"},
        trust_env=False,timeout=12)
    if response.is_error:
        raise ValueError(response.json().get("detail","요청 실패"))
    return response.json()


@mcp.tool()
def search_knowledge(query:str,order:str="relevance",offset:int=0)->list:
    """Search public titles, keywords and IDs. Use sparse to surface less linked material."""
    return call("search",params={"q":query,"order":order,"offset":offset})


@mcp.tool()
def get_context_bundle(question:str,root:str|None=None,mode:str="reuse",action:str="investigate",
                       direction:str="both",links:list[str]|None=None,depth:int=1)->dict:
    """Begin a private study. Mode: reuse, independent, challenge, alternative.
    Pass the displayed id@version as root or omit for a new question."""
    return call("research",dict(question=question,root=root,mode=mode,action=action,
                                direction=direction,links=links or [],depth=depth))


@mcp.tool()
def submit_research_draft(result:dict)->dict:
    """Submit only new objects or a context request. Human review in the local web app is required."""
    staged=call("draft",result)
    return {"run":staged["run"],"status":"private_draft","review":"http://127.0.0.1:8765/#run/"+staged["run"]}


if __name__=="__main__":
    mcp.run(transport="stdio")
