# 🦆 Rubber Duck

**The Voice-First, Dual-Agent Developer Assistant.**

Rubber Duck is an intelligent pair programmer that redefines engineering productivity. Instead of typing long prompts, developers can naturally "rubber-duck" their problems out loud. While the **Voice Agent** handles real-time, low-latency conversation, the **Dashboard Agent** simultaneously processes deep architectural context to render dynamic UI elements, code diagrams, and Git histories in real-time.

---

## 🚀 Key Features

* **Dual-Agent Architecture:** One agent handles real-time voice conversation, while a second agent simultaneously renders the UI.
* **Voice-First Interaction:** Brainstorm and solve problems out loud ("Rubber Ducking") instead of typing long prompts. Powered by Vapi.
* **Deep Code Understanding:** We go beyond basic RAG. Rubber Duck relies on **Graph-Aware AST parsing** (via Tree-sitter) that actually understands how your functions and classes connect.
* **Seamless Integrations:** Plugs directly into your GitHub, local files, and Vercel environments to pull live deployment statuses and PR histories.
* **Proactive Visual Dashboard:** As you chat, the UI dynamically displays architecture diagrams, code explanations, and git histories updated live.

---

## 🛠️ Tech Stack

* **Frontend:** React + Vite (Dynamic, premium Vercel/Linear dark-mode UI)
* **Backend:** Python + FastAPI (High-performance async API)
* **AI Engine:** LangGraph + Groq API (Lightning-fast reasoning)
* **Voice Infrastructure:** Vapi (Browser-based webhook integration)
* **Vector & Memory:** Qdrant (Codebase embeddings & historical session memory)
* **Code Parsing:** Python AST + Tree-sitter (for graph retrieval)

---

## 🧠 The 3 Developer Modes

1. **Learning Mode:** Explains complex codebase architecture, fetches documentation, and draws visual relationship diagrams to help you understand what a component does.
2. **Debugging Mode:** Instantly traces errors through the call graph, identifies the root cause, shows affected files, pulls logs from Vercel, and suggests a fix.
3. **Coding Mode:** Guides your implementation step-by-step using current file context and recent GitHub commit history to figure out what you should do next.

---

## ⚙️ How the Code Pipeline Works

Unlike basic vector search, Rubber Duck actually maps out your code:
1. **AST Parsing:** Extracts functions, classes, imports, and internal function calls.
2. **Graph Building:** Constructs a call graph so the agent knows who calls what.
3. **Smart Chunking:** Code is chunked strictly by function/class boundaries, no accidental midpoint splits.
4. **Graph-Aware Retrieval:** When searching, the AI not only finds the requested function, but also pulls its surrounding call graph neighbors.

---

## 🚀 Installation & Setup

### Prerequisites
- Python 3.10+
- Node.js 18+
- Accounts/Keys for: Groq, GitHub, Qdrant, Vapi, and Vercel.

### 1. Backend Setup (FastAPI)
Navigate to the root directory and set up your Python environment:
```bash
# Create and activate virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

Create a `.env` file in the root directory:
```env
GROQ_API_KEY=your_groq_key
GITHUB_TOKEN=your_github_token
QDRANT_URL=your_qdrant_url
QDRANT_API_KEY=your_qdrant_key
VAPI_SECRET=your_vapi_secret
VERCEL_TOKEN=your_vercel_token
```

Run the backend server:
```bash
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend Setup (React/Vite)
Navigate to the UI folder:
```bash
cd rubber-duck-ui

# Install dependencies
npm install

# Run the dev server
npm run dev
```

---

## 📂 Project Structure

```text
rubber-duck/
├── app/                      # FastAPI Backend
│   ├── main.py               # API entry point
│   ├── routes/               # Hit by Vapi & Frontend
│   ├── agents/               # LangGraph Dual-Agent Definitions
│   ├── tools/                # Integrations (AST, Github, Vercel, Qdrant)
│   └── utils/                # Smart chunking and formatting logic
├── rubber-duck-ui/           # React + Vite Frontend
│   ├── src/
│   │   ├── App.jsx           # Main Dashboard logic
│   │   └── App.css           # Premium Dark-mode themes
│   └── package.json          
├── .env                      # Environment Variables
├── requirements.txt          # Python dependencies
└── README.md
```

## 🌍 Community & Scaling
As Rubber Duck grows, we plan to implement IDE Native Extensions (VS Code / JetBrains), open support for Enterprise languages (Java, Go, Rust), and deploy global community memory pools to solve universal errors together.
