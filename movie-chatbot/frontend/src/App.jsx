import React from "react";
import Chat from "./components/Chat";

export default function App() {
  return (
    <div className="container">
      <h1>🎬 Movie Chatbot</h1>
      <p className="subtitle">
        Ask about films, studios, genres, years, or recommendations.
      </p>
      <Chat />
      <footer>Powered by FastAPI + Ollama (local LLM)</footer>
    </div>
  );
}