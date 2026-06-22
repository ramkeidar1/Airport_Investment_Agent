import ReactMarkdown from "react-markdown";

interface Props {
  role: "user" | "assistant";
  content: string;
  streaming?: boolean;
}

export default function MessageBubble({ role, content, streaming }: Props) {
  return (
    <div className={`bubble bubble--${role}`}>
      <span className="bubble__label">{role === "user" ? "You" : "Agent"}</span>
      <div className="bubble__text">
        {role === "assistant" ? (
          <ReactMarkdown>{content}</ReactMarkdown>
        ) : (
          content
        )}
        {streaming && <span className="bubble__cursor" />}
      </div>
    </div>
  );
}
