import { BASE_URL } from "./config";
import type { SSEEvent } from "./types";

export async function sendMessage(threadId: string, message: string): Promise<void> {
  const res = await fetch(`${BASE_URL}/chat/${threadId}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message }),
  });
  if (!res.ok) throw new Error("Failed to send message");
}

export function connectSSE(onEvent: (event: SSEEvent) => void): () => void {
  const source = new EventSource(`${BASE_URL}/events`);

  source.onmessage = (e) => {
    try {
      const event: SSEEvent = JSON.parse(e.data);
      onEvent(event);
    } catch {
      // ignore malformed events
    }
  };

  source.onerror = () => {
    source.close();
  };

  return () => source.close();
}
