import { useState } from "react";

const EXAMPLE_QUESTIONS = [
  "What's the total revenue by category last month?",
  "Who are the top 5 customers by total spend?",
  "What's the average order value per month?",
];

interface QuestionInputProps {
  disabled: boolean;
  onSubmit: (question: string) => void;
}

export function QuestionInput({ disabled, onSubmit }: QuestionInputProps) {
  const [value, setValue] = useState("");

  const submit = () => {
    if (!value.trim() || disabled) return;
    onSubmit(value);
    setValue("");
  };

  return (
    <div className="panel">
      <label className="label" htmlFor="question-input">
        Ask a question about the store's data
      </label>
      <textarea
        id="question-input"
        className="textarea"
        rows={3}
        placeholder='e.g. "What’s the total revenue by category last month?"'
        value={value}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) submit();
        }}
        disabled={disabled}
      />
      <div className="chip-row">
        {EXAMPLE_QUESTIONS.map((q) => (
          <button
            key={q}
            type="button"
            className="chip"
            disabled={disabled}
            onClick={() => {
              setValue(q);
            }}
          >
            {q}
          </button>
        ))}
      </div>
      <div className="actions">
        <button type="button" className="btn btn-primary" disabled={disabled || !value.trim()} onClick={submit}>
          {disabled ? "Generating..." : "Generate SQL"}
        </button>
        <span className="hint">Ctrl/Cmd + Enter to submit</span>
      </div>
    </div>
  );
}
