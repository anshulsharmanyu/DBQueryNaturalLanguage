import type { ConversationTurn } from "../hooks/useQueryFlow";

interface HistoryPanelProps {
  turns: ConversationTurn[];
  onSelect: (turnId: string) => void;
}

function summarize(turn: ConversationTurn): string {
  switch (turn.state.phase) {
    case "generating":
      return "Thinking…";
    case "clarifying":
      return "Needs clarification";
    case "unanswerable":
      return "Unanswerable";
    case "proposalReady":
      return "Ready to run";
    case "proposalInvalid":
      return "Validation failed";
    case "executing":
      return "Running…";
    case "result": {
      const { rowCount, truncated } = turn.state.result;
      return `${rowCount} row${rowCount === 1 ? "" : "s"}${truncated ? " (truncated)" : ""}`;
    }
    case "executionFailed":
      return "Execution failed";
    case "generateFailed":
      return "Generation failed";
    default:
      return "";
  }
}

export function HistoryPanel({ turns, onSelect }: HistoryPanelProps) {
  if (turns.length === 0) {
    return (
      <div className="panel history-panel">
        <h2 className="panel-title">History</h2>
        <p className="meta">Questions you ask this session will show up here. Resets on page refresh.</p>
      </div>
    );
  }

  return (
    <div className="panel history-panel">
      <h2 className="panel-title">History ({turns.length})</h2>
      <ul className="history-list">
        {[...turns].reverse().map((turn) => (
          <li key={turn.id}>
            <button type="button" className="history-item" onClick={() => onSelect(turn.id)}>
              <span className="history-question">{turn.question}</span>
              <span className="history-meta">{summarize(turn)}</span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
