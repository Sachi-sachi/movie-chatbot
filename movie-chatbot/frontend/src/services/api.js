const API_BASE = import.meta.env.VITE_API_BASE || "http://localhost:8000";

export async function sendMessage(message, history = []) {
  const payload = {
    message,
    history: history.map(h => ({ role: h.role, content: h.content }))
  };
  const r = await fetch(`${API_BASE}/api/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!r.ok) throw new Error("API error");
  return await r.json();
}
