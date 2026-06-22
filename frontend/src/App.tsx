import SessionSidebar from "./components/SessionSidebar";
import ChatWindow from "./components/ChatWindow";
import Dashboard from "./components/Dashboard";
import { useSessions } from "./hooks/useSessions";
import "./App.css";

export default function App() {
  const {
    sessionList,
    activeThreadId,
    setActiveThreadId,
    activeMessages,
    activeScores,
    isSending,
    handleNewChat,
    handleRenameSession,
    handleDeleteSession,
    handleSend,
  } = useSessions();

  return (
    <div className="layout">
      <SessionSidebar
        sessions={sessionList}
        activeThreadId={activeThreadId}
        onSelect={setActiveThreadId}
        onNew={handleNewChat}
        onDelete={handleDeleteSession}
        onRename={handleRenameSession}
      />
      <ChatWindow
        threadId={activeThreadId}
        messages={activeMessages}
        onSend={handleSend}
        isSending={isSending}
      />
      <Dashboard scores={activeScores} />
    </div>
  );
}
