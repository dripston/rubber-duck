from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.agents.agent import run_agent
from app.tools.github_tool import get_file_structure
from app.tools.ast_tool import parse_file
from app.tools.qdrant_tool import embed_codebase, search_qdrant
from app.tools.graph_tool import build_call_graph, graph_aware_search

router = APIRouter()

class RepoRequest(BaseModel):
    repo_url: str


class ASTParseRequest(BaseModel):
    file_path: str
    content: str


class SearchRequest(BaseModel):
    query: str
    repo_url: str


class AgentRequest(BaseModel):
    transcript: str
    repo_url: str


@router.post("/test/github")
async def test_github_structure(request: RepoRequest):
    """Test endpoint for fetching repo file structure."""
    result = await get_file_structure(request.repo_url)
    
    if isinstance(result, dict) and "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    
    return result


@router.post("/test/ast")
async def test_ast_parse(request: ASTParseRequest):
    """Test endpoint for parsing code with AST/Tree-sitter."""
    return parse_file(request.file_path, request.content)


@router.post("/test/embed")
async def test_embed_codebase(request: RepoRequest):
    """Test endpoint for embedding a full repository."""
    result = await embed_codebase(request.repo_url)
    if isinstance(result, dict) and "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@router.post("/test/search")
async def test_search_qdrant(request: SearchRequest):
    """Test endpoint for semantic search in embedded repo chunks."""
    result = search_qdrant(request.query, request.repo_url, top_k=5)
    if isinstance(result, dict) and "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@router.post("/test/graph/build")
async def test_build_graph(request: RepoRequest):
    """Test endpoint for building reverse call graph metadata."""
    result = build_call_graph(request.repo_url)
    if isinstance(result, dict) and "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@router.post("/test/graph/search")
async def test_graph_search(request: SearchRequest):
    """Test endpoint for graph-aware semantic search."""
    result = graph_aware_search(request.query, request.repo_url, top_k=5)
    if isinstance(result, dict) and "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@router.post("/test/agent")
async def test_agent(request: AgentRequest):
    """Test endpoint for full LangGraph agent execution."""
    result = await run_agent(request.transcript, request.repo_url)
    if isinstance(result, dict) and "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return result
