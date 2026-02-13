import React, { useState, useRef } from "react";
import { sendMessage } from "../services/api";
import MessageBubble from "./MessageBubble";

export default function Chat() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const listRef = useRef(null);

  const onSend = async () => {
    const text = input.trim();
    if (!text) return;
    setInput("");
    const next = [...messages, { role: "user", content: text }];
    setMessages(next);
    setLoading(true);
    try {
      const res = await sendMessage(text, next);
      setMessages([...next, { role: "assistant", content: res.answer }]);
      // Optionally: show sources
      if (res.sources?.length) {
        const srcLines = res.sources.slice(0, 5).map(
          (s) => `• ${s.Film} (${s.Year}) — ${s.Genre}, RT ${s["Rotten Tomatoes %"].toFixed(0)}%`
        );
        setMessages((prev) => [...prev, {
          role: "assistant",
          content: "Sources from your dataset:\n" + srcLines.join("\n")
        }]);
      }
    } catch (e) {
      setMessages([...next, { role: "assistant", content: "Error contacting server." }]);
    } finally {
      setLoading(false);
      listRef.current?.scrollTo(0, listRef.current.scrollHeight);
    }
  };

  return (
    <div className="chat">
      <div className="chat-list" ref={listRef}>
        {messages.map((m, i) => (
          <MessageBubble key={i} role={m.role} content={m.content} />
        ))}
        {loading && <div className="typing">MovieBot is thinking…</div>}
      </div>
      <div className="chat-input">
        <input
          placeholder="e.g., Top action films after 2010 by audience score"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" ? onSend() : null}
        />
        <button onClick={onSend} disabled={loading || !input.trim()}>Send</button>
      </div>
    </div>
  );
}