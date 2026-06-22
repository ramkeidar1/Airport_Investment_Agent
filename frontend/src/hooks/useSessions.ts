import { useEffect, useReducer, useState } from "react";
import { connectSSE, sendMessage } from "../api/chat";
import { createSession, listSessions, deleteSession, fetchSessionState } from "../api/sessions";
import { reducer } from "./sessionReducer";

export function useSessions() {
  const [sessions, dispatch] = useReducer(reducer, new Map());
  const [activeThreadId, setActiveThreadId] = useState<string | null>(null);

  useEffect(() => {
    const cleanup = connectSSE((event) => {
      if (event.type === "token" && event.text) {
        dispatch({ type: "TOKEN", thread_id: event.thread_id, text: event.text });
      } else if (event.type === "scores" && event.data) {
        dispatch({ type: "SCORES", thread_id: event.thread_id, data: event.data });
      } else if (event.type === "done") {
        dispatch({ type: "DONE", thread_id: event.thread_id });
      }
    });
    return cleanup;
  }, []);

  useEffect(() => {
    listSessions().then(async (list) => {
      dispatch({ type: "SESSIONS_LOADED", sessions: list });
      await Promise.all(
        list.map(async (s) => {
          const state = await fetchSessionState(s.thread_id);
          if (state) {
            dispatch({
              type: "SESSION_RESTORED",
              thread_id: s.thread_id,
              messages: state.messages,
              scores: state.scores,
            });
          }
        })
      );
    });
  }, []);

  async function handleNewChat() {
    const session = await createSession();
    dispatch({ type: "SESSION_ADDED", thread_id: session.thread_id, name: session.name });
    setActiveThreadId(session.thread_id);
  }

  function handleRenameSession(threadId: string, name: string) {
    dispatch({ type: "SESSION_RENAMED", thread_id: threadId, name });
  }

  async function handleDeleteSession(threadId: string) {
    await deleteSession(threadId);
    dispatch({ type: "SESSION_DELETED", thread_id: threadId });
    if (activeThreadId === threadId) setActiveThreadId(null);
  }

  async function handleSend(threadId: string, text: string) {
    dispatch({ type: "MESSAGE_SENT", thread_id: threadId, content: text });
    await sendMessage(threadId, text);
  }

  const sessionList = Array.from(sessions.entries()).map(([thread_id, data]) => ({
    thread_id,
    name: data.name,
  }));

  const activeSession = activeThreadId ? sessions.get(activeThreadId) : null;

  return {
    sessionList,
    activeThreadId,
    setActiveThreadId,
    activeMessages: activeSession?.messages ?? [],
    activeScores: activeSession?.scores ?? null,
    isSending: activeSession?.sending ?? false,
    handleNewChat,
    handleRenameSession,
    handleDeleteSession,
    handleSend,
  };
}
