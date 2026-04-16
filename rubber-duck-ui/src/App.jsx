import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useVapi } from "./hooks/useVapi";

const BASE_URL = "http://localhost:8000";

/* ═══════════════════════════════════════════════════════
   SVG ICON COMPONENTS
   ═══════════════════════════════════════════════════════ */
const Icon = {
  Brain: (p) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" {...p}>
      <path d="M12 2a5 5 0 0 1 4.5 7.2A5 5 0 0 1 20 14a5 5 0 0 1-4 4.9V22h-1v-3.1A5 5 0 0 1 12 19a5 5 0 0 1-3-1.1V22H8v-3.1A5 5 0 0 1 4 14a5 5 0 0 1 3.5-4.8A5 5 0 0 1 12 2z"/>
      <path d="M12 2v7M8.5 7l3.5 2 3.5-2"/>
    </svg>
  ),
  Search: (p) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" {...p}>
      <circle cx="11" cy="11" r="7"/><path d="m21 21-4.35-4.35"/>
    </svg>
  ),
  Zap: (p) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" {...p}>
      <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>
    </svg>
  ),
  File: (p) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" {...p}>
      <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/>
    </svg>
  ),
  Book: (p) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" {...p}>
      <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M4 4.5A2.5 2.5 0 0 1 6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5z"/>
    </svg>
  ),
  Lightbulb: (p) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" {...p}>
      <path d="M9 18h6M10 22h4"/><path d="M12 2a7 7 0 0 0-4 12.7V17h8v-2.3A7 7 0 0 0 12 2z"/>
    </svg>
  ),
  Code: (p) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" {...p}>
      <polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/>
    </svg>
  ),
  AlertTriangle: (p) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" {...p}>
      <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>
    </svg>
  ),
  Folder: (p) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" {...p}>
      <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>
    </svg>
  ),
  Link: (p) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" {...p}>
      <path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>
    </svg>
  ),
  Wrench: (p) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" {...p}>
      <path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>
    </svg>
  ),
  GitCommit: (p) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" {...p}>
      <circle cx="12" cy="12" r="4"/><line x1="1.05" y1="12" x2="8" y2="12"/><line x1="16" y1="12" x2="22.95" y2="12"/>
    </svg>
  ),
  Terminal: (p) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" {...p}>
      <polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/>
    </svg>
  ),
  Rocket: (p) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" {...p}>
      <path d="M4.5 16.5c-1.5 1.26-2 5-2 5s3.74-.5 5-2c.71-.84.7-2.13-.09-2.91a2.18 2.18 0 0 0-2.91-.09z"/><path d="M12 15l-3-3a22 22 0 0 1 2-3.95A12.88 12.88 0 0 1 22 2c0 2.72-.78 7.5-6 11a22.35 22.35 0 0 1-4 2z"/><path d="M9 12H4s.55-3.03 2-4c1.62-1.08 5 0 5 0"/><path d="M12 15v5s3.03-.55 4-2c1.08-1.62 0-5 0-5"/>
    </svg>
  ),
  Mic: (p) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" {...p}>
      <path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" y1="19" x2="12" y2="23"/><line x1="8" y1="23" x2="16" y2="23"/>
    </svg>
  ),
  Chart: (p) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" {...p}>
      <line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/>
    </svg>
  ),
  Clipboard: (p) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" {...p}>
      <path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/><rect x="8" y="2" width="8" height="4" rx="1" ry="1"/>
    </svg>
  ),
  Triangle: (p) => (
    <svg viewBox="0 0 24 24" fill="currentColor" {...p}>
      <polygon points="12 2 22 20 2 20"/>
    </svg>
  ),
  ArrowRight: (p) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" {...p}>
      <line x1="5" y1="12" x2="19" y2="12"/><polyline points="12 5 19 12 12 19"/>
    </svg>
  ),
  Quote: (p) => (
    <svg viewBox="0 0 24 24" fill="currentColor" {...p}>
      <path d="M14 11h3a2 2 0 0 1-2 2v2a4 4 0 0 0 4-4V7h-5v4zM5 11h3a2 2 0 0 1-2 2v2a4 4 0 0 0 4-4V7H5v4z"/>
    </svg>
  ),
  CheckCircle: (p) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" {...p}>
      <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/>
    </svg>
  ),
  Copy: (p) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" {...p}>
      <rect x="9" y="9" width="13" height="13" rx="2" ry="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>
    </svg>
  )
};

const MODES = [
  { key: "learning", label: "Learn", Ico: Icon.Brain },
  { key: "debugging", label: "Debug", Ico: Icon.Search },
  { key: "coding", label: "Code", Ico: Icon.Zap },
];

/* ═══════════════════════════════════════════════════════
   INTERACTIVE PARTICLE GLOBE (Canvas)
   ═══════════════════════════════════════════════════════ */
const COLORS = {
  learning: { r: 167, g: 139, b: 250 },
  debugging: { r: 248, g: 113, b: 113 },
  coding: { r: 52, g: 211, b: 153 },
};

function fibSphere(n) {
  const pts = [];
  const goldenAngle = Math.PI * (3 - Math.sqrt(5));
  for (let i = 0; i < n; i++) {
    const y = 1 - (i / (n - 1)) * 2;
    const r = Math.sqrt(1 - y * y);
    const theta = goldenAngle * i;
    pts.push({ x: Math.cos(theta) * r, y, z: Math.sin(theta) * r });
  }
  return pts;
}

function ParticleGlobe({ mode, listening }) {
  const canvasRef = useRef(null);
  const stateRef = useRef({
    mouseX: 0, mouseY: 0, mouseInside: false, rotY: 0, rotX: 0,
    basePoints: fibSphere(260), time: 0, breathe: 0,
  });
  const rafRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const dpr = window.devicePixelRatio || 1;

    const resize = () => {
      const rect = canvas.getBoundingClientRect();
      canvas.width = rect.width * dpr;
      canvas.height = rect.height * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };
    resize();
    window.addEventListener("resize", resize);

    const onMove = (e) => {
      const rect = canvas.getBoundingClientRect();
      stateRef.current.mouseX = ((e.clientX - rect.left) / rect.width - 0.5) * 2;
      stateRef.current.mouseY = ((e.clientY - rect.top) / rect.height - 0.5) * 2;
      stateRef.current.mouseInside = true;
    };
    const onLeave = () => { stateRef.current.mouseInside = false; };
    canvas.addEventListener("mousemove", onMove);
    canvas.addEventListener("mouseleave", onLeave);

    return () => {
      window.removeEventListener("resize", resize);
      canvas.removeEventListener("mousemove", onMove);
      canvas.removeEventListener("mouseleave", onLeave);
      if (rafRef.current) cancelAnimationFrame(rafRef.current);
    };
  }, []);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const S = stateRef.current;

    const draw = () => {
      const rect = canvas.getBoundingClientRect();
      const w = rect.width;
      const h = rect.height;
      const cx = w / 2;
      const cy = h / 2;
      const radius = Math.min(w, h) * 0.36;

      ctx.clearRect(0, 0, w, h);
      S.time += 0.008;

      const targetRotY = S.mouseInside ? S.mouseX * 0.6 : S.time * 0.4;
      const targetRotX = S.mouseInside ? -S.mouseY * 0.4 : Math.sin(S.time * 0.3) * 0.15;
      S.rotY += (targetRotY - S.rotY) * 0.04;
      S.rotX += (targetRotX - S.rotX) * 0.04;

      const breatheTarget = listening ? Math.sin(S.time * 2.5) * 0.12 + 0.06 : 0;
      S.breathe += (breatheTarget - S.breathe) * 0.06;

      const col = COLORS[mode] || COLORS.learning;
      const cosY = Math.cos(S.rotY), sinY = Math.sin(S.rotY);
      const cosX = Math.cos(S.rotX), sinX = Math.sin(S.rotX);

      const projected = S.basePoints.map((p, idx) => {
        let px = p.x, py = p.y, pz = p.z;
        if (listening) {
          const wave = Math.sin(S.time * 3 + idx * 0.15) * 0.08;
          const expand = 1 + S.breathe + wave;
          px *= expand; py *= expand; pz *= expand;
        }
        let x1 = px * cosY - pz * sinY, z1 = px * sinY + pz * cosY;
        let y1 = py * cosX - z1 * sinX, z2 = py * sinX + z1 * cosX;
        return { x: x1, y: y1, z: z2, idx };
      });
      projected.sort((a, b) => a.z - b.z);

      const grd = ctx.createRadialGradient(cx, cy, 0, cx, cy, radius * 1.5);
      grd.addColorStop(0, `rgba(${col.r},${col.g},${col.b},${listening ? 0.08 : 0.03})`);
      grd.addColorStop(1, `rgba(${col.r},${col.g},${col.b},0)`);
      ctx.fillStyle = grd;
      ctx.fillRect(0, 0, w, h);

      for (const pt of projected) {
        const depth = (pt.z + 1) / 2;
        const sx = cx + pt.x * radius, sy = cy + pt.y * radius;
        const size = 0.8 + depth * 2.2;
        const alpha = 0.08 + depth * 0.72;

        ctx.beginPath();
        ctx.arc(sx, sy, size, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(${col.r},${col.g},${col.b},${alpha.toFixed(2)})`;
        ctx.fill();

        if (depth > 0.7 && listening) {
          ctx.beginPath();
          ctx.arc(sx, sy, size * 3, 0, Math.PI * 2);
          ctx.fillStyle = `rgba(${col.r},${col.g},${col.b},${((depth - 0.7) * 0.3).toFixed(2)})`;
          ctx.fill();
        }
      }

      const frontPts = projected.filter(p => p.z > 0);
      for (let i = 0; i < frontPts.length; i++) {
        for (let j = i + 1; j < frontPts.length; j++) {
          const a = frontPts[i], b = frontPts[j];
          const dist = Math.sqrt((a.x - b.x)**2 + (a.y - b.y)**2 + (a.z - b.z)**2);
          if (dist < 0.35) {
            ctx.beginPath();
            ctx.moveTo(cx + a.x * radius, cy + a.y * radius);
            ctx.lineTo(cx + b.x * radius, cy + b.y * radius);
            ctx.strokeStyle = `rgba(${col.r},${col.g},${col.b},${((1 - dist / 0.35) * 0.12).toFixed(3)})`;
            ctx.lineWidth = 0.5;
            ctx.stroke();
          }
        }
      }

      rafRef.current = requestAnimationFrame(draw);
    };

    rafRef.current = requestAnimationFrame(draw);
    return () => { if (rafRef.current) cancelAnimationFrame(rafRef.current); };
  }, [mode, listening]);

  return <canvas ref={canvasRef} className="globe-canvas" aria-label="Interactive particle globe" />;
}

/* ═══════════════════════════════════════════════════════
   WAVEFORM
   ═══════════════════════════════════════════════════════ */
function Waveform({ active, count = 14 }) {
  return (
    <div className={`wave ${active ? "active" : ""}`}>
      {Array.from({ length: count }, (_, i) => (
        <span key={i} className="wave-bar" style={{ "--h": `${5 + Math.random() * 20}px`, animationDelay: `${(i * 0.05).toFixed(2)}s` }} />
      ))}
    </div>
  );
}

function useClock() {
  const [t, setT] = useState(() => fmt());
  useEffect(() => { const id = setInterval(() => setT(fmt()), 1000); return () => clearInterval(id); }, []);
  return t;
}
function fmt() {
  return new Date().toLocaleTimeString("en-US", { hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false });
}

/* ═══════════════════════════════════════════════════════
   MAIN APP
   ═══════════════════════════════════════════════════════ */
export default function App() {
  const [isListening, setIsListening] = useState(false);
  const [mode, setMode] = useState("learning");
  const [dashboard, setDashboard] = useState(null);
  const [voiceResp, setVoiceResp] = useState("");
  const [analysisStatus, setAnalysisStatus] = useState("");
  const [sessionId, setSessionId] = useState("");
  const [repoUrl, setRepoUrl] = useState("");
  const [connectedRepoUrl, setConnectedRepoUrl] = useState("");
  const [connecting, setConnecting] = useState(false);
  const [err, setErr] = useState("");
  const { startCall, stopCall, speakResponse, isActive } = useVapi();

  const pollRef = useRef(null);
  const lastSpokenRef = useRef({ text: "", at: 0 });
  const clock = useClock();
  const connected = !!sessionId;

  const applyDashboardPayload = useCallback((d) => {
    if (d.mode) setMode(d.mode);
    if (d.status) setAnalysisStatus(d.status);
    if (d.dashboard !== undefined) {
      const hasDashboardKeys = d.dashboard && typeof d.dashboard === "object" && Object.keys(d.dashboard).length > 0;
      setDashboard(hasDashboardKeys ? d.dashboard : null);
    }
    if (d.voice_response) setVoiceResp(d.voice_response);
  }, []);

  const connect = useCallback(async () => {
    if (!repoUrl.trim() || connecting) return;
    setConnecting(true); setErr("");
    try {
      const r = await fetch(`${BASE_URL}/session/start`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ repo_url: repoUrl.trim() }),
      });
      if (!r.ok) throw new Error("Connection failed");
      const d = await r.json();
      setSessionId(d.session_id || "");
      setConnectedRepoUrl(repoUrl.trim());
      setDashboard(null); setVoiceResp(""); setAnalysisStatus("idle");
    } catch (e) {
      setErr(e.message);
    } finally {
      setConnecting(false);
    }
  }, [repoUrl, connecting]);

  useEffect(() => {
    if (!sessionId) return;
    let stream; let reconnectTimer; let closed = false;
    const connectStream = () => {
      if (closed) return;
      stream = new EventSource(`${BASE_URL}/dashboard/stream/${sessionId}`);
      stream.onmessage = (event) => {
        try { applyDashboardPayload(JSON.parse(event.data)); } catch {}
      };
      stream.onerror = () => {
        stream.close();
        if (!closed) reconnectTimer = setTimeout(connectStream, 2000);
      };
    };
    connectStream();
    return () => { closed = true; clearTimeout(reconnectTimer); if (stream) stream.close(); };
  }, [applyDashboardPayload, sessionId]);

  useEffect(() => {
    if (!sessionId) return;
    const poll = async () => {
      try {
        const r = await fetch(`${BASE_URL}/dashboard/${sessionId}`);
        if (!r.ok) return;
        applyDashboardPayload(await r.json());
      } catch {}
    };
    pollRef.current = setInterval(poll, 5000);
    return () => clearInterval(pollRef.current);
  }, [applyDashboardPayload, sessionId]);

  useEffect(() => { setIsListening(isActive); }, [isActive]);

  useEffect(() => {
    const text = String(voiceResp || "").trim();
    if (!isActive || !text) return;
    if (analysisStatus !== "done") return;
    if (text === "Got it, analyzing now..." || text === "I analyzed your request.") return;
    const normalized = text.toLowerCase().replace(/\s+/g, " ").trim();
    const last = lastSpokenRef.current;
    if (normalized === last.text) return;
    lastSpokenRef.current = { text: normalized, at: Date.now() };
    void speakResponse(text);
  }, [analysisStatus, isActive, speakResponse, voiceResp]);

  const onKey = useCallback((e) => { if (e.key === "Enter") connect(); }, [connect]);
  const toggleCall = useCallback(async () => {
    const repoForCall = connectedRepoUrl || repoUrl.trim();
    try {
      setErr("");
      if (!sessionId) return setErr("Connect repository first");
      if (isListening) await stopCall();
      else await startCall(repoForCall, sessionId);
    } catch (e) {
      setErr(e.message || "Voice call failed");
    }
  }, [connectedRepoUrl, isListening, repoUrl, sessionId, startCall, stopCall]);

  const DashIcon = mode === "learning" ? Icon.Brain : mode === "debugging" ? Icon.Search : Icon.Zap;
  const isStreaming = analysisStatus && ["idle", "error", "done", "fast_done"].indexOf(analysisStatus) === -1;

  return (
    <div className={`app-shell mode-${mode}`}>
      <div className="grid-bg" />
      <div className="ambient-glow" />

      {/* ── LEFT ──────────────────────────────────────── */}
      <aside className="left-panel">
        <div className="brand">
          <span className="brand-name">Rubber Duck</span>
          <span className="brand-ver">v1.0 — voice-first ai</span>
        </div>

        <div className="globe-section">
          <div className="globe-wrap" onClick={toggleCall} role="button" tabIndex={0} onKeyDown={e => e.key === "Enter" && toggleCall()} aria-label="Toggle listening">
            <ParticleGlobe mode={mode} listening={isListening} />
          </div>
          <div className={`status-line ${isListening ? "active" : ""}`}>
            <span className="status-pip" />
            {isListening ? "Listening..." : "Tap globe to speak"}
          </div>
          <Waveform active={isListening} />
          <div className="mode-tabs" role="radiogroup">
            {MODES.map(m => (
              <button key={m.key} className={`mode-tab ${m.key} ${mode === m.key ? "on" : ""}`} onClick={() => setMode(m.key)} role="radio" aria-checked={mode === m.key}>
                <m.Ico /> {m.label}
              </button>
            ))}
          </div>
        </div>

        <div className="controls">
          <div>
            <div className="field-label">Repository</div>
            <input className="repo-input" placeholder="github.com/user/repo" value={repoUrl} onChange={e => setRepoUrl(e.target.value)} onKeyDown={onKey} />
          </div>
          <button className={`connect-btn ${connected ? "done" : ""}`} onClick={connect} disabled={connecting || !repoUrl.trim()}>
            {connecting ? "Embedding codebase..." : connected ? "Connected" : "Connect Repository"}
          </button>
          {connected && (
            <div className="sess-chip">
              <span className="sess-pip" />
              <span className="sess-id" title={sessionId}>{sessionId.slice(0, 8)}...{sessionId.slice(-4)}</span>
            </div>
          )}
          {err && (
            <div className="sess-chip" style={{ borderColor: 'var(--alert)', background: 'rgba(239, 68, 68, 0.1)' }}>
              <span className="sess-id" style={{ color: 'var(--alert)' }}>{err}</span>
            </div>
          )}
        </div>
      </aside>

      {/* ── RIGHT ─────────────────────────────────────── */}
      <main className="right-panel">
        <div className="dash-head">
          <h1 className="dash-title">
            <span className="icon"><DashIcon /></span>
            {mode === "learning" ? "Learning Dashboard" : mode === "debugging" ? "Debug Dashboard" : "Coding Dashboard"}
          </h1>
          <span className="dash-clock">
            {analysisStatus ? `${analysisStatus} • ` : ""}
            {clock}
          </span>
        </div>

        <div className="dash-grid">
          {!connected ? (
            <EmptyState connected={connected} />
          ) : !dashboard && !isStreaming ? (
            <EmptyState connected={connected} />
          ) : isStreaming ? (
            <TerminalLoader updates={dashboard?.tool_updates} />
          ) : mode === "learning" ? (
            <LearningDash data={dashboard} voice={voiceResp} />
          ) : mode === "debugging" ? (
            <DebugDash data={dashboard} voice={voiceResp} />
          ) : (
            <CodingDash data={dashboard} voice={voiceResp} />
          )}
        </div>
      </main>
    </div>
  );
}

/* ═══════════════════════════════════════════════════════
   TERMINAL LOADER
   ═══════════════════════════════════════════════════════ */
const TOOL_MAP = {
  memory: { label: "Recalling past sessions...", Ico: Icon.Brain },
  github: { label: "Reading files from GitHub...", Ico: Icon.Folder },
  qdrant: { label: "Searching codebase...", Ico: Icon.Search },
  vercel: { label: "Checking deployment status...", Ico: Icon.Triangle },
  web: { label: "Searching documentation...", Ico: Icon.Link },
  graph: { label: "Mapping function relationships...", Ico: Icon.Chart },
  agent: { label: "Reasoning over context...", Ico: Icon.Zap },
  default: { label: "Processing...", Ico: Icon.Rocket }
};

function TerminalLoader({ updates = [] }) {
  const listRef = useRef(null);
  useEffect(() => {
    if (listRef.current) listRef.current.scrollTop = listRef.current.scrollHeight;
  }, [updates]);

  return (
    <div className="terminal-wrapper span">
      <div className="term-head">
        <div className="term-dots">
          <div className="td r"></div><div className="td y"></div><div className="td g"></div>
        </div>
        <div className="term-title">rubber-duck ~ build</div>
      </div>
      <div className="term-body" ref={listRef}>
        {(updates || []).map((u, i) => {
          const mapping = TOOL_MAP[u.tool] || TOOL_MAP[u.tool?.toLowerCase()] || TOOL_MAP.default;
          const Ico = mapping.Ico;
          return (
            <div key={i} className="term-line">
              <span className="term-arr">&gt;</span>
              <span className="term-ico"><Ico /></span>
              <span className="term-txt">{mapping.label}</span>
            </div>
          );
        })}
        <div className="term-line pulse">
          <span className="term-arr">&gt;</span>
          <span className="term-cursor"/>
        </div>
      </div>
    </div>
  );
}

/* ═══════════════════════════════════════════════════════
   EMPTY STATE
   ═══════════════════════════════════════════════════════ */
function EmptyState({ connected }) {
  return (
    <div className="empty span">
      <div className="empty-orb"><div className="empty-ring" /><div className="empty-dot" /></div>
      <h2>{connected ? "Ready to assist" : "Connect a repository"}</h2>
      <p>
        {connected
          ? "Tap the globe and start speaking. Your voice will be processed and results appear here in real-time."
          : "Paste a GitHub repo URL and hit Connect. Rubber Duck will embed and understand your codebase."}
      </p>
      <span className="empty-tag">
        {connected ? "tap globe → speak → get results" : "paste repo → connect → start"}
      </span>
    </div>
  );
}

/* ═══════════════════════════════════════════════════════
   VOICE BAR (QUOTE)
   ═══════════════════════════════════════════════════════ */
function VoiceBar({ text }) {
  if (!text || text === "None") return null;
  return (
    <div className="voice-quote span">
      <div className="quote-blob">
        <Icon.Mic />
      </div>
      <p className="quote-text">{text}</p>
    </div>
  );
}

/* ═══════════════════════════════════════════════════════
   LEARNING DASHBOARD
   ═══════════════════════════════════════════════════════ */
function LearningDash({ data, voice }) {
  return (
    <>
      <VoiceBar text={voice} />

      {data.explanation && data.explanation !== "None" && (
        <div className="card-minimal span c-mode" style={{ animationDelay: '0.05s' }}>
          <div className="card-minimal-over">
            <span className="c-label"><Icon.Book /> Explanation</span>
            <div className="explanation-core">{data.explanation}</div>
          </div>
        </div>
      )}

      {data.analogies?.length > 0 && (
        <div className="span" style={{ animationDelay: '0.1s' }}>
          <div className="card-grid">
            {data.analogies.map((a, i) => {
              const text = typeof a === "string" ? a : [a?.title, a?.description, a?.statement].filter(Boolean).join(" — ");
              if (!text || text === "None") return null;
              return (
                <div key={i} className="analogy-card">
                  <Icon.Quote className="analogy-ico" />
                  <div className="analogy-text">{text}</div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {data.examples?.length > 0 && (
        <div className="span" style={{ animationDelay: '0.15s' }}>
          <div className="card-grid">
            {data.examples.map((ex, i) => {
              const obj = typeof ex === "string" ? { code: ex } : ex;
              const hasCode = !!obj.code;
              const text = [obj.title, obj.description].filter(Boolean).join(" — ");
              if (!text && !hasCode) return null;
              return (
                <div key={i} className="example-block">
                  <div className="ex-head">
                    <div className="ex-dots"><span className="ex-dot"/><span className="ex-dot"/><span className="ex-dot"/></div>
                    {obj.title && <div className="ex-title">{obj.title}</div>}
                    {hasCode && <Icon.Copy className="ex-copy" />}
                  </div>
                  {text && <div className="ex-desc">{text}</div>}
                  {hasCode && <div className="ex-body">{obj.code}</div>}
                </div>
              );
            })}
          </div>
        </div>
      )}

      {data.diagrams?.length > 0 && (
        <div className="card-minimal span" style={{ animationDelay: '0.2s' }}>
           <span className="c-label"><Icon.Chart /> Step Flow</span>
           <div className="flow-diagram">
            {data.diagrams.map((d, i) => {
              const text = typeof d === "string" ? d : d?.description || d?.step || d?.title || "";
              if (!text || text === "None") return null;
              return (
                <div key={i} className="flow-step">
                  <div className="flow-circle">{i + 1}</div>
                  <div className="flow-text">{text}</div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {data.sources?.length > 0 && (
        <div className="span" style={{ animationDelay: '0.25s' }}>
          <div className="sources-list">
            {data.sources.map((s, i) => {
              const text = typeof s === "string" ? s : s.title || s.url;
              if (!text || text === "None") return null;
              return (
                <div key={i} className="source-pill">
                  <Icon.Link /> {text}
                </div>
              );
            })}
          </div>
        </div>
      )}
    </>
  );
}

/* ═══════════════════════════════════════════════════════
   DEBUG DASHBOARD
   ═══════════════════════════════════════════════════════ */
function DebugDash({ data, voice }) {
  return (
    <>
      <VoiceBar text={voice} />

      {data.error_summary && data.error_summary !== "None" && (
         <div className="card-minimal span err-border" style={{ animationDelay: '0.05s' }}>
            <span className="c-label"><Icon.AlertTriangle /> Error Summary</span>
            <div className="explanation-core">{data.error_summary}</div>
         </div>
      )}

      {data.root_cause && data.root_cause !== "None" && (
         <div className="card-minimal span warn-border" style={{ animationDelay: '0.1s' }}>
            <span className="c-label"><Icon.Zap /> Root Cause</span>
            <div className="explanation-core">{data.root_cause}</div>
         </div>
      )}

      {data.affected_files?.length > 0 && (
         <div className="card-minimal" style={{ animationDelay: '0.15s' }}>
            <span className="c-label"><Icon.Folder /> Affected Files</span>
            <ul className="mono-list">
              {data.affected_files.map((f, i) => {
                 const p = typeof f === "string" ? f : f?.path || f?.file;
                 if (!p || p === "None") return null;
                 return <li key={i}><Icon.File /> {p}</li>;
              })}
            </ul>
         </div>
      )}

      {data.call_chain?.length > 0 && (
         <div className="card-minimal" style={{ animationDelay: '0.2s' }}>
            <span className="c-label"><Icon.Link /> Call Chain</span>
            <div className="call-chain">
               {data.call_chain.map((c, i) => {
                 const n = typeof c === "string" ? c : c?.name || c?.function;
                 if (!n || n === "None") return null;
                 return (
                   <div key={i} className="chain-link">
                     <span className="chain-chip">{n}</span>
                     {i < data.call_chain.length - 1 && <Icon.ArrowRight className="chain-arr" />}
                   </div>
                 );
               })}
            </div>
         </div>
      )}

      {data.suggested_fix && data.suggested_fix !== "None" && (
         <div className="card-minimal span success-border" style={{ animationDelay: '0.25s' }}>
            <span className="c-label"><Icon.CheckCircle /> Suggested Fix</span>
            <div className="explanation-core fix">{data.suggested_fix}</div>
         </div>
      )}

      {data.vercel_logs && (
        (() => {
          const isMissing = ["none", "no logs available", "no vercel logs found.", "not available"].includes(data.vercel_logs.toLowerCase().trim());
          if (isMissing) {
            return (
              <div className="card-minimal span" style={{ animationDelay: '0.3s' }}>
                 <span className="c-label"><Icon.Triangle /> Vercel Logs</span>
                 <div className="explanation-core" style={{ color: 'var(--text-3)' }}>Not available</div>
              </div>
            );
          }
          return (
             <details className="card-minimal span logs-acc" style={{ animationDelay: '0.3s' }}>
                <summary className="c-label"><Icon.Triangle /> Vercel Logs</summary>
                <div className="log-block">{data.vercel_logs}</div>
             </details>
          );
        })()
      )}
    </>
  );
}

/* ═══════════════════════════════════════════════════════
   CODING DASHBOARD
   ═══════════════════════════════════════════════════════ */
function CodingDash({ data, voice }) {
  return (
    <>
      <VoiceBar text={voice} />

      {data.steps?.length > 0 && (
         <div className="span" style={{ animationDelay: '0.05s' }}>
            <div className="steps-container">
               {data.steps.map((s, i) => {
                 const desc = typeof s === "string" ? s : s?.description || s?.step;
                 if (!desc || desc === "None") return null;
                 return (
                   <div key={i} className="step-card">
                     <div className="step-badge">{i + 1}</div>
                     <div className="step-text">{desc}</div>
                   </div>
                 );
               })}
            </div>
         </div>
      )}

      {data.recent_commits?.length > 0 && (
         <div className="card-minimal span" style={{ animationDelay: '0.1s' }}>
            <span className="c-label"><Icon.GitCommit /> Recent Commits</span>
            <div className="commit-timeline">
               {data.recent_commits.map((c, i) => {
                 if (!c) return null;
                 const sha = typeof c === "string" ? c.slice(0, 7) : (c.sha || c.hash || "").slice(0, 7);
                 const msg = typeof c === "string" ? c.slice(7) : c.message || c.msg || "";
                 return (
                   <div key={i} className="commit-node">
                     <div className="commit-dot" />
                     <div className="commit-content">
                       <span className="commit-sha">{sha}</span>
                       <span className="commit-msg">{msg}</span>
                     </div>
                   </div>
                 );
               })}
            </div>
         </div>
      )}

      {data.file_context?.length > 0 && (
         <div className="card-minimal" style={{ animationDelay: '0.15s' }}>
            <span className="c-label"><Icon.Folder /> File Context</span>
            <ul className="mono-list">
              {data.file_context.map((f, i) => {
                 const p = typeof f === "string" ? f : f?.path || f?.file;
                 if (!p || p === "None") return null;
                 return <li key={i}><Icon.File /> {p}</li>;
              })}
            </ul>
         </div>
      )}

      {data.vercel_status && data.vercel_status !== "None" && data.vercel_status !== "No status available" && (
         <div className="card-minimal" style={{ animationDelay: '0.2s' }}>
            <span className="c-label"><Icon.Triangle /> Vercel Status</span>
            <div className="v-badge">{data.vercel_status}</div>
         </div>
      )}

      {data.what_to_do_next && data.what_to_do_next !== "None" && (
         <div className="pulse-card span" style={{ animationDelay: '0.25s' }}>
            <div className="pulse-content">
              <span className="c-label no-mb"><Icon.Rocket /> Action Required</span>
              <div className="action-text">{data.what_to_do_next} <Icon.ArrowRight className="arr" /></div>
            </div>
         </div>
      )}
    </>
  );
}
