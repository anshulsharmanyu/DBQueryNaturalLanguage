import { useState } from "react";
import type { DebugInfo } from "../types/apiTypes";

interface DebugPanelProps {
  debug: DebugInfo;
}

export function DebugPanel({ debug }: DebugPanelProps) {
  const [open, setOpen] = useState(false);

  return (
    <div className="panel debug-panel">
      <button type="button" className="link-btn" onClick={() => setOpen((o) => !o)}>
        {open ? "Hide" : "Show"} debug info (system prompt, schema context, raw model output)
      </button>
      {open && (
        <div className="debug-content">
          <div>
            <h3>System prompt</h3>
            <pre className="code-block">{debug.systemPrompt}</pre>
          </div>
          <div>
            <h3>Schema context sent to the model</h3>
            <pre className="code-block">{debug.schemaContext}</pre>
          </div>
          <div>
            <h3>Raw model JSON</h3>
            <pre className="code-block">{debug.rawModelJson}</pre>
          </div>
          {debug.validationWarnings.length > 0 && (
            <div>
              <h3>Validation warnings</h3>
              <ul className="note-list">
                {debug.validationWarnings.map((w, i) => (
                  <li key={i}>{w}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
