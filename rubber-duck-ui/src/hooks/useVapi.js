import { useCallback, useEffect, useRef, useState } from "react";
import Vapi from "@vapi-ai/web";

const BASE_URL = "http://localhost:8000";
let sharedVapi = null;
let sharedPublicKey = "";

function getOrCreateVapi(publicKey) {
  if (!sharedVapi || sharedPublicKey !== publicKey) {
    sharedVapi = new Vapi(publicKey);
    sharedPublicKey = publicKey;
  }
  return sharedVapi;
}

export function useVapi() {
  const [isActive, setIsActive] = useState(false);
  const vapiRef = useRef(null);
  const isStartingRef = useRef(false);
  const callContextRef = useRef({ repoUrl: "", sessionId: "" });
  const lastSubmittedRef = useRef("");

  useEffect(() => {
    const publicKey =
      import.meta.env.VITE_VAPI_PUBLIC_KEY ||
      import.meta.env.VAPI_PUBLIC_KEY ||
      import.meta.env.VAPI_PUBLIC_API_KEY;
    if (!publicKey) {
      console.error("[useVapi] Missing Vapi public key in env");
      return;
    }

    const vapi = getOrCreateVapi(publicKey);
    vapiRef.current = vapi;

    const forceDisableNoiseProcessor = async () => {
      try {
        const dailyCall = vapiRef.current?.call;
        if (dailyCall?.updateInputSettings) {
          await dailyCall.updateInputSettings({
            audio: {
              processor: {
                type: "none",
              },
            },
          });
          console.log("[useVapi] forced audio processor: none");
        }
      } catch (err) {
        console.warn("[useVapi] failed to disable noise processor", err);
      }
    };

    const interruptSpeech = () => {
      const current = vapiRef.current;
      if (current && typeof current.stopSpeaking === "function") {
        try {
          current.stopSpeaking();
        } catch {
          // noop
        }
      }
      if (typeof window !== "undefined" && window.speechSynthesis) {
        try {
          window.speechSynthesis.cancel();
        } catch {
          // noop
        }
      }
    };

    const handleCallStart = () => {
      console.log("[useVapi] call-start");
      setIsActive(true);
      forceDisableNoiseProcessor();
    };
    // Turn buffer: accumulate transcript fragments and submit once per user turn.
    const pending = { text: "", timer: null, inUserSpeech: false };
    const dedupeRef = { key: "", at: 0 };

    const submitTranscript = (fullTranscript) => {
      const { repoUrl, sessionId } = callContextRef.current;
      if (!fullTranscript || !repoUrl || !sessionId) return;

      const now = Date.now();
      const dedupeKey = `${sessionId}|${fullTranscript}`;
      if (dedupeRef.key === dedupeKey && now - dedupeRef.at < 4000) return;
      dedupeRef.key = dedupeKey;
      dedupeRef.at = now;
      lastSubmittedRef.current = dedupeKey;

      console.log("[useVapi] submitting transcript:", fullTranscript);

      void fetch(`${BASE_URL}/vapi/webhook`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: {
            type: "function-call",
            functionCall: {
              name: "process_transcript",
              parameters: {
                transcript: fullTranscript,
                repo_url: repoUrl,
                session_id: sessionId,
              },
            },
          },
        }),
      })
        .then(async (res) => {
          const data = await res.json().catch(() => ({}));
          console.log("[useVapi] backend transcript forwarded", {
            status: res.status,
            ok: res.ok,
            data,
          });
        })
        .catch((err) => {
          console.error("[useVapi] backend webhook forward failed", err);
        });
    };

    const flushPendingTranscript = () => {
      const fullTranscript = pending.text.trim();
      pending.text = "";
      if (!fullTranscript) return;
      submitTranscript(fullTranscript);
    };

    const handleCallEnd = () => {
      console.log("[useVapi] call-end");
      clearTimeout(pending.timer);
      flushPendingTranscript();
      isStartingRef.current = false;
      setIsActive(false);
    };
    const handleError = (err) => {
      console.error("[useVapi] error", err);
      isStartingRef.current = false;
      setIsActive(false);
    };
    const queueTranscriptFragment = (fragment) => {
      const text = String(fragment || "").trim();
      if (!text) return;
      pending.text = pending.text ? `${pending.text} ${text}` : text;
      clearTimeout(pending.timer);
      pending.timer = setTimeout(flushPendingTranscript, 1200);
    };

    const handleMessage = (message) => {
      console.log("[useVapi] message", message);
      if (message?.type === "status-update") console.log("[useVapi] status-update", message);
      if (message?.type === "speech-update" && message?.role === "user") {
        if (message?.status === "started") {
          interruptSpeech();
          pending.inUserSpeech = true;
          clearTimeout(pending.timer);
        }
        if (message?.status === "stopped") {
          pending.inUserSpeech = false;
          clearTimeout(pending.timer);
          pending.timer = setTimeout(flushPendingTranscript, 450);
        }
      }
      if (
        message?.type === "transcript" &&
        message?.transcriptType === "final" &&
        message?.role === "user"
      ) {
        queueTranscriptFragment(message?.transcript);
      }

      // Fallback path: some Vapi sessions emit user text only via conversation-update.
      if (message?.type === "conversation-update" && Array.isArray(message?.messages)) {
        const userMessages = message.messages.filter((m) => m?.role === "user");
        const lastUser = userMessages[userMessages.length - 1];
        const candidate =
          lastUser?.transcript ||
          lastUser?.content ||
          (Array.isArray(lastUser?.contentParts)
            ? lastUser.contentParts.map((p) => p?.text || "").join(" ")
            : "");
        if (candidate) queueTranscriptFragment(candidate);
      }
    };

    vapi.on("call-start", handleCallStart);
    vapi.on("call-end", handleCallEnd);
    vapi.on("error", handleError);
    vapi.on("message", handleMessage);

    return () => {
      try {
        vapi.off("call-start", handleCallStart);
        vapi.off("call-end", handleCallEnd);
        vapi.off("error", handleError);
        vapi.off("message", handleMessage);
      } catch {
        // noop
      }
      vapiRef.current = null;
      isStartingRef.current = false;
      clearTimeout(pending.timer);
    };
  }, []);

  const startCall = useCallback(async (repoUrl, sessionId) => {
    const vapi = vapiRef.current;
    if (!vapi) {
      throw new Error("Vapi is not initialized. Set VITE_VAPI_PUBLIC_KEY or VAPI_PUBLIC_KEY in root .env");
    }
    if (!repoUrl || !sessionId) {
      throw new Error("repoUrl and sessionId are required");
    }
    if (isStartingRef.current) {
      console.log("[useVapi] startCall skipped (already starting)");
      return;
    }
    if (isActive) {
      console.log("[useVapi] startCall skipped (already active)");
      return;
    }
    isStartingRef.current = true;
    callContextRef.current = { repoUrl, sessionId };
    console.log("[useVapi] startCall", { repoUrl, sessionId });

    const assistant = {
      model: {
        provider: "groq",
        model: "llama-3.3-70b-versatile",
        messages: [
          {
            role: "system",
            content:
              "You are Rubber Duck, a voice-first developer assistant. Keep your own response to a very short acknowledgement only. Do not provide the full explanation yourself. Never read out repo_url, session_id, or technical parameters.",
          },
        ],
      },
      voice: { provider: "11labs", voiceId: "paula" },
      silenceTimeoutSeconds: 120,
      maxDurationSeconds: 600,
      firstMessage: "Hey! I am Rubber Duck. What are you working on?",
      serverUrl: `${BASE_URL}/vapi/webhook`,
    };

    try {
      await vapi.start(assistant);
      setIsActive(true);
    } finally {
      isStartingRef.current = false;
    }
  }, [isActive]);

  const stopCall = useCallback(async () => {
    const vapi = vapiRef.current;
    if (!vapi) return;
    console.log("[useVapi] stopCall");
    await vapi.stop();
    isStartingRef.current = false;
    setIsActive(false);
  }, []);

  const speakResponse = useCallback(async (text) => {
    const message = String(text || "").trim();
    if (!message) return;
    const vapi = vapiRef.current;
    if (vapi && typeof vapi.say === "function") {
      try {
        await vapi.say(message);
        return;
      } catch (err) {
        console.warn("[useVapi] vapi.say failed, falling back to browser speech", err);
      }
    }

    if (typeof window !== "undefined" && window.speechSynthesis) {
      try {
        window.speechSynthesis.cancel();
        const utterance = new SpeechSynthesisUtterance(message);
        window.speechSynthesis.speak(utterance);
      } catch (err) {
        console.warn("[useVapi] browser speech failed", err);
      }
    }
  }, []);

  return { startCall, stopCall, speakResponse, isActive };
}

export default useVapi;
