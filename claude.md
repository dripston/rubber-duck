# Rubber Duck — Project Context for Claude

## What we're building
A voice-first developer assistant with 3 modes: Learning, Debugging, and Coding.
The user speaks via Vapi (browser-based, no phone calls). The backend processes the transcript, runs a LangGraph agent, and returns structured data to render on the frontend dashboard.

## Architecture
- **Frontend**: React + Vite (separate repo, build later)
- **Backend**: Python + FastAPI (this repo)
- **Agent**: LangGraph with tools
- **Memory**: Qdrant (vector DB for codebase embeddings + session memory)
- **Brain**: groq(groq API) via langchain-groq
- **Voice**: Vapi (browser SDK, webhook hits our backend)
- **Code Understanding**: AST parsing + Tree-sitter + simplified graph retrieval
- **Integrations**: GitHub API, Vercel API

## Folder Structure
app/
  main.py               # FastAPI entry point
  routes/               # API route handlers
  agents/               # LangGraph agent definition
  tools/                # Agent tools
    github_tool.py      # GitHub API integration
    qdrant_tool.py      # Qdrant embed + search
    ast_tool.py         # AST parsing + Tree-sitter
    graph_tool.py       # Simplified graph retrieval
    vercel_tool.py      # Vercel API
    web_search_tool.py  # Web search for learning mode
  utils/
    chunker.py          # Smart code chunking
    formatter.py        # Response formatter
.env
requirements.txt
CLAUDE.md

## Environment Variables
GROQ_API_KEY=
GITHUB_TOKEN=
QDRANT_URL=
QDRANT_API_KEY=
VAPI_SECRET=
VERCEL_TOKEN=

## The 3 Modes

### Learning Mode
- User asks conceptual questions ("why is useEffect used?" "what does this middleware do?")
- Agent explains like a teacher and storyteller
- Searches the web for docs and explanations of concepts found in the codebase
- Response includes: explanation, diagram data, analogies, examples
- Right panel renders: paragraphs + visual diagrams + concept breakdowns

### Debugging Mode
- User describes an error or bug ("I'm getting a 401 on my auth route")
- Agent traces the error through the codebase using AST + graph retrieval
- Response includes: error summary, root cause, affected files, line numbers, suggested fix, Vercel logs if relevant
- Right panel renders: full dashboard with all of the above sections

### Coding Mode
- User asks "is this correct?" or "what should I do next?" or "how do I implement X?"
- Agent reads current files, GitHub commit history, file structure, Vercel deployment status
- Response includes: step by step guidance, file context, recent changes, what to do next
- Right panel renders: dashboard with commit history, file trace, guidance steps, Vercel status

## Code Understanding Pipeline
This is what makes Rubber Duck different from basic RAG:

### Step 1 — AST Parsing (ast_tool.py)
- Use Python `ast` module for .py files
- Use `py-tree-sitter` with JavaScript/TypeScript grammar for .js/.ts files
- Extract from each file:
  - All function names and their line numbers
  - All class names
  - All import statements
  - All function calls inside each function

### Step 2 — Graph Building (graph_tool.py)
- Build a simple call graph from AST results:
  - Each function is a node
  - Each function call is an edge
- Store as metadata in Qdrant:
  - `calls: [list of functions this function calls]`
  - `called_by: [list of functions that call this function]`
  - `imports: [list of imports in this file]`

### Step 3 — Smart Chunking (utils/chunker.py)
- Instead of chunking by token count, chunk by function/class boundaries
- Each chunk = one complete function or class
- Never split a function across two chunks

### Step 4 — Qdrant Storage (qdrant_tool.py)
Each chunk stored in Qdrant has:
- `content`: raw code of the function/class
- `file_path`: where it lives
- `repo_url`: which repo
- `type`: function | class | module
- `name`: function or class name
- `calls`: list of functions it calls
- `called_by`: list of functions that call it
- `imports`: imports in the file
- `start_line`: line number in file
- `end_line`: line number in file

### Step 5 — Graph-aware Retrieval
When searching Qdrant:
1. Find top K semantically similar chunks
2. For each result, also fetch its `calls` and `called_by` neighbors
3. Return the chunk + one level of call graph context
This means the agent understands relationships, not just similarity.

### Step 6 — Session Memory
Every conversation stored in Qdrant as vectors:
- What the user asked
- What mode it was
- What files were involved
- What the resolution was
Agent uses this to remember past sessions and get smarter over time.

## Agent Tools
1. `detect_mode` — classifies user voice input into learning / debugging / coding
2. `embed_codebase` — parses AST, builds call graph, chunks by function, embeds into Qdrant
3. `search_qdrant` — semantic search + graph-aware neighbor retrieval
4. `read_files` — reads raw file contents from GitHub repo
5. `get_file_structure` — returns full folder/file tree
6. `get_github_history` — fetches recent commits, diffs, PR history
7. `trace_error` — given error message, finds relevant files and functions via AST + Qdrant
8. `get_vercel_status` — fetches deployment status, build logs, errors
9. `search_web` — searches for documentation (learning mode)
10. `store_session` — stores conversation in Qdrant session memory
11. `recall_session` — retrieves relevant past sessions for context
12. `format_response` — formats output into mode-specific dashboard JSON

## Response Format
Every agent response must return structured JSON:
{
  "mode": "learning" | "debugging" | "coding",
  "voice_response": "what Vapi speaks back to the user",
  "dashboard": {
    // learning mode:
    "explanation": "...",
    "diagrams": [],
    "analogies": [],
    "examples": [],
    "sources": [],

    // debugging mode:
    "error_summary": "...",
    "root_cause": "...",
    "affected_files": [],
    "call_chain": [],
    "suggested_fix": "...",
    "vercel_logs": "...",

    // coding mode:
    "steps": [],
    "file_context": [],
    "recent_commits": [],
    "vercel_status": "...",
    "what_to_do_next": "..."
  }
}

## Build Order
- Step 1 ✅ — FastAPI setup + health check
- Step 2 ✅ — GitHub API integration
- Step 3 — AST parsing + Tree-sitter (ast_tool.py)
- Step 4 — Smart chunker by function boundaries (utils/chunker.py)
- Step 5 — Qdrant embed with full metadata + session memory (qdrant_tool.py)
- Step 6 — Graph-aware retrieval (graph_tool.py)
- Step 7 — LangGraph agent wiring all tools
- Step 8 — Mode detection + Claude reasoning
- Step 9 — Vapi webhook integration
- Step 10 — Vercel + web search tools
- Step 11 — Response formatter
- Step 12 — Frontend (React + Vite)

## Rules for Claude
- Always build one step at a time
- Never skip ahead unless told to
- Always test each step before moving on
- Keep code modular — one responsibility per file
- Never hardcode API keys
- Always use async FastAPI routes
- Use LangGraph for all agent logic, never raw loops
- Every tool must have proper error handling
- AST parsing must handle errors gracefully (malformed files, unsupported languages)