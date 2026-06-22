import type { AirportScore } from "../api/types";

export interface Message {
  role: "user" | "assistant";
  content: string;
  streaming?: boolean;
}

export interface SessionData {
  name: string;
  messages: Message[];
  scores?: Record<string, AirportScore>;
  sending: boolean;
}

export type SessionsState = Map<string, SessionData>;

export type Action =
  | { type: "SESSIONS_LOADED"; sessions: Array<{ thread_id: string; name: string }> }
  | { type: "SESSION_RESTORED"; thread_id: string; messages: Message[]; scores: Record<string, AirportScore> | null }
  | { type: "SESSION_ADDED"; thread_id: string; name: string }
  | { type: "SESSION_DELETED"; thread_id: string }
  | { type: "SESSION_RENAMED"; thread_id: string; name: string }
  | { type: "MESSAGE_SENT"; thread_id: string; content: string }
  | { type: "TOKEN"; thread_id: string; text: string }
  | { type: "SCORES"; thread_id: string; data: Record<string, AirportScore> }
  | { type: "DONE"; thread_id: string };

export function reducer(state: SessionsState, action: Action): SessionsState {
  const next = new Map(state);

  switch (action.type) {
    case "SESSIONS_LOADED": {
      for (const s of action.sessions) {
        if (!next.has(s.thread_id)) {
          next.set(s.thread_id, { name: s.name, messages: [], sending: false });
        }
      }
      return next;
    }

    case "SESSION_RESTORED": {
      const session = next.get(action.thread_id);
      if (!session) return state;
      next.set(action.thread_id, {
        ...session,
        messages: action.messages,
        scores: action.scores ?? undefined,
      });
      return next;
    }

    case "SESSION_ADDED": {
      next.set(action.thread_id, { name: action.name, messages: [], sending: false });
      return next;
    }

    case "SESSION_DELETED": {
      next.delete(action.thread_id);
      return next;
    }

    case "SESSION_RENAMED": {
      const session = next.get(action.thread_id);
      if (!session) return state;
      next.set(action.thread_id, { ...session, name: action.name });
      return next;
    }

    case "MESSAGE_SENT": {
      const session = next.get(action.thread_id);
      if (!session) return state;
      next.set(action.thread_id, {
        ...session,
        messages: [...session.messages, { role: "user", content: action.content }],
        sending: true,
      });
      return next;
    }

    case "TOKEN": {
      const session = next.get(action.thread_id);
      if (!session) return state;
      const msgs = [...session.messages];
      const last = msgs[msgs.length - 1];
      if (last?.role === "assistant" && last.streaming) {
        msgs[msgs.length - 1] = { ...last, content: last.content + action.text };
      } else {
        msgs.push({ role: "assistant", content: action.text, streaming: true });
      }
      next.set(action.thread_id, { ...session, messages: msgs });
      return next;
    }

    case "SCORES": {
      const session = next.get(action.thread_id);
      if (!session) return state;
      next.set(action.thread_id, { ...session, scores: action.data });
      return next;
    }

    case "DONE": {
      const session = next.get(action.thread_id);
      if (!session) return state;
      next.set(action.thread_id, {
        ...session,
        sending: false,
        messages: session.messages.map((m) =>
          m.streaming ? { ...m, streaming: false } : m
        ),
      });
      return next;
    }

    default:
      return state;
  }
}
