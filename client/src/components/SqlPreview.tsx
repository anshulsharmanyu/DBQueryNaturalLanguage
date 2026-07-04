import { useEffect, useState } from "react";

interface SqlPreviewProps {
  sql: string;
  explanation?: string;
  assumptions?: string[];
  warnings?: string[];
  isRunning: boolean;
  onRun: (sql: string, wasHandEdited: boolean) => void;
}

export function SqlPreview({
  sql,
  explanation,
  assumptions = [],
  warnings = [],
  isRunning,
  onRun,
}: SqlPreviewProps) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(sql);

  useEffect(() => {
    setDraft(sql);
    setEditing(false);
  }, [sql]);

  const handEdited = draft.trim() !== sql.trim();

  return (
    <div className="panel">
      {explanation && <p className="explanation">{explanation}</p>}
      {assumptions.length > 0 && (
        <ul className="note-list assumptions">
          {assumptions.map((a, i) => (
            <li key={i}>{a}</li>
          ))}
        </ul>
      )}
      {warnings.length > 0 && (
        <ul className="note-list warnings">
          {warnings.map((w, i) => (
            <li key={i}>{w}</li>
          ))}
        </ul>
      )}
      <div className="sql-block">
        <div className="sql-block-header">
          <span>SQL{handEdited ? " (edited)" : ""}</span>
          <button type="button" className="link-btn" onClick={() => setEditing((e) => !e)}>
            {editing ? "Preview" : "Edit"}
          </button>
        </div>
        {editing ? (
          <textarea
            className="textarea code"
            rows={6}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            spellCheck={false}
          />
        ) : (
          <pre className="code-block">{draft}</pre>
        )}
      </div>
      <div className="actions">
        <button
          type="button"
          className="btn btn-primary"
          disabled={isRunning || !draft.trim()}
          onClick={() => onRun(draft, handEdited)}
        >
          {isRunning ? "Running..." : "Run"}
        </button>
      </div>
    </div>
  );
}
