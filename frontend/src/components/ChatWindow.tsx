import { useEffect, useRef, useState } from "react";
import MessageBubble from "./MessageBubble";
import type { Message } from "../hooks/sessionReducer";

export type { Message } from "../hooks/sessionReducer";

interface Props {
  threadId: string | null;
  messages: Message[];
  onSend: (threadId: string, text: string) => void;
  isSending: boolean;
}

function useSpeechInput(onResult: (text: string) => void) {
  const recogRef = useRef<SpeechRecognition>(null);

  function start(onEnd: () => void) {
    const SR = window.SpeechRecognition ?? window.webkitSpeechRecognition;
    if (!SR) return;
    const r = new SR();
    r.lang = "en-US";
    r.interimResults = false;
    r.onresult = (e: SpeechRecognitionEvent) =>
      onResult(e.results[0][0].transcript);
    r.onend = onEnd;
    r.onerror = onEnd;
    r.start();
    recogRef.current = r;
  }

  function stop() {
    recogRef.current?.stop();
  }

  return { start, stop };
}

export default function ChatWindow({ threadId, messages, onSend, isSending }: Props) {
  const [input, setInput] = useState("");
  const [isListening, setIsListening] = useState(false);
  const [ttsEnabled, setTtsEnabled] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);

  const speech = useSpeechInput((transcript) => {
    if (threadId && transcript) {
      setIsListening(false);
      onSend(threadId, transcript);
    }
  });

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  useEffect(() => {
    if (!ttsEnabled) return;
    const last = messages[messages.length - 1];
    if (last?.role === "assistant" && !last.streaming && last.content) {
      window.speechSynthesis.cancel();
      window.speechSynthesis.speak(new SpeechSynthesisUtterance(last.content));
    }
  }, [messages, ttsEnabled]);

  function handleSend() {
    const text = input.trim();
    if (!text || !threadId || isSending) return;
    setInput("");
    onSend(threadId, text);
  }

  function handleKeyDown(e: React.KeyboardEvent) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  }

  function handleMicClick() {
    if (isListening) {
      speech.stop();
      setIsListening(false);
    } else {
      setIsListening(true);
      speech.start(() => setIsListening(false));
    }
  }

  function handleTtsToggle() {
    window.speechSynthesis.cancel();
    setTtsEnabled((v) => !v);
  }

  if (!threadId) {
    return (
      <main className="chat chat--empty">
        <p>Select a session or create a new one to start.</p>
      </main>
    );
  }

  return (
    <main className="chat">
      <div className="chat__messages">
        {messages.map((msg, i) => (
          <MessageBubble
            key={i}
            role={msg.role}
            content={msg.content}
            streaming={msg.streaming}
          />
        ))}
        {isSending && messages[messages.length - 1]?.role === "user" && (
          <div className="bubble bubble--assistant">
            <span className="bubble__label">Agent</span>
            <div className="bubble__text bubble__thinking">
              <span /><span /><span />
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>
      <div className="chat__input-row">
        <button
          className={`chat__mic${isListening ? " chat__mic--listening" : ""}`}
          onClick={handleMicClick}
          disabled={isSending}
          title={isListening ? "Stop listening" : "Voice input"}
        >
          {isListening ? "■" : "🎤"}
        </button>
        <textarea
          className="chat__input"
          placeholder={isSending ? "Waiting for response..." : "Type a message..."}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          rows={1}
          disabled={isSending}
        />
        <button
          className={`chat__tts${ttsEnabled ? " chat__tts--on" : ""}`}
          onClick={handleTtsToggle}
          title={ttsEnabled ? "Mute voice output" : "Enable voice output"}
        >
          🔊
        </button>
        <button
          className="chat__send"
          onClick={handleSend}
          disabled={!input.trim() || isSending}
        >
          {isSending ? "..." : "Send"}
        </button>
      </div>
    </main>
  );
}
