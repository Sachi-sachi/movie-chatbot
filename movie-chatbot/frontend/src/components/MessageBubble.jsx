import React from "react";

export default function MessageBubble({ role, content }) {
  const isUser = role === "user";
  return (
    <div className={`bubble ${isUser ? "user" : "bot"}`}>
      <div className="bubble-role">{isUser ? "You" : "MovieBot"}</div>
      <div className="bubble-content">
        {content.split("\n").map((line, idx) => <p key={idx}>{line}</p>)}
      </div>
    </div>
  );
}
``