import { useState, useRef, useEffect } from "react";

interface Session {
  thread_id: string;
  name: string;
}

interface Props {
  sessions: Session[];
  activeThreadId: string | null;
  onSelect: (threadId: string) => void;
  onNew: () => void;
  onDelete: (threadId: string) => void;
  onRename: (threadId: string, name: string) => void;
}

export default function SessionSidebar({ sessions, activeThreadId, onSelect, onNew, onDelete, onRename }: Props) {
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editValue, setEditValue] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (editingId) inputRef.current?.select();
  }, [editingId]);

  function startEdit(threadId: string, currentName: string) {
    setEditingId(threadId);
    setEditValue(currentName);
  }

  function commitEdit() {
    if (editingId) {
      const trimmed = editValue.trim();
      if (trimmed) onRename(editingId, trimmed);
    }
    setEditingId(null);
  }

  function cancelEdit() {
    setEditingId(null);
  }

  return (
    <aside className="sidebar">
      <div className="sidebar__header">Sessions</div>
      <ul className="sidebar__list">
        {sessions.map((s) => (
          <li
            key={s.thread_id}
            className={`sidebar__item ${s.thread_id === activeThreadId ? "sidebar__item--active" : ""}`}
            onClick={() => { if (editingId !== s.thread_id) onSelect(s.thread_id); }}
          >
            {editingId === s.thread_id ? (
              <input
                ref={inputRef}
                className="sidebar__item-input"
                value={editValue}
                onChange={(e) => setEditValue(e.target.value)}
                onBlur={commitEdit}
                onKeyDown={(e) => {
                  if (e.key === "Enter") commitEdit();
                  if (e.key === "Escape") cancelEdit();
                }}
                onClick={(e) => e.stopPropagation()}
              />
            ) : (
              <span className="sidebar__item-name">{s.name}</span>
            )}
            <div className="sidebar__item-actions">
              <button
                className="sidebar__item-rename"
                onClick={(e) => { e.stopPropagation(); startEdit(s.thread_id, s.name); }}
                title="Rename session"
              >
                <svg xmlns="http://www.w3.org/2000/svg" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" />
                  <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z" />
                </svg>
              </button>
              <button
                className="sidebar__item-delete"
                onClick={(e) => { e.stopPropagation(); onDelete(s.thread_id); }}
                title="Delete session"
              >
                <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <polyline points="3 6 5 6 21 6" />
                  <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6" />
                  <path d="M10 11v6" />
                  <path d="M14 11v6" />
                  <path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2" />
                </svg>
              </button>
            </div>
          </li>
        ))}
      </ul>
      <button className="sidebar__new" onClick={onNew}>
        + New Chat
      </button>
    </aside>
  );
}
