import { BASE_URL } from "./config";
import type { Session, AirportScore } from "./types";

export async function createSession(): Promise<Session> {
  const res = await fetch(`${BASE_URL}/sessions`, { method: "POST" });
  if (!res.ok) throw new Error("Failed to create session");
  return res.json();
}

export async function listSessions(): Promise<Session[]> {
  const res = await fetch(`${BASE_URL}/sessions`);
  if (!res.ok) throw new Error("Failed to list sessions");
  return res.json();
}

export async function deleteSession(threadId: string): Promise<void> {
  const res = await fetch(`${BASE_URL}/sessions/${threadId}`, { method: "DELETE" });
  if (!res.ok) throw new Error("Failed to delete session");
}

export async function fetchSessionState(
  threadId: string
): Promise<{ messages: { role: "user" | "assistant"; content: string }[]; scores: Record<string, AirportScore> | null } | null> {
  const res = await fetch(`${BASE_URL}/sessions/${threadId}/state`);
  if (!res.ok) return null;
  const data = await res.json();
  const messages = (data.messages ?? []).map((m: { role: string; content: string }) => ({
    role: (m.role === "human" ? "user" : "assistant") as "user" | "assistant",
    content: m.content,
  }));
  return { messages, scores: data.scores ?? null };
}
