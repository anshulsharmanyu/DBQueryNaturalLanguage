import { useState } from "react";

interface ClarificationPromptProps {
  clarifyingQuestion: string;
  disabled: boolean;
  onAnswer: (answer: string) => void;
}

export function ClarificationPrompt({ clarifyingQuestion, disabled, onAnswer }: ClarificationPromptProps) {
  const [answer, setAnswer] = useState("");

  const submit = () => {
    if (!answer.trim() || disabled) return;
    onAnswer(answer);
  };

  return (
    <div className="panel panel-clarify">
      <div className="clarify-question">
        <span className="badge">Needs clarification</span>
        <p>{clarifyingQuestion}</p>
      </div>
      <textarea
        className="textarea"
        rows={2}
        placeholder="Your answer..."
        value={answer}
        onChange={(e) => setAnswer(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) submit();
        }}
        disabled={disabled}
        autoFocus
      />
      <div className="actions">
        <button type="button" className="btn btn-primary" disabled={disabled || !answer.trim()} onClick={submit}>
          {disabled ? "Thinking..." : "Submit answer"}
        </button>
      </div>
    </div>
  );
}
