import type { DebugInfo } from "../types/apiTypes";
import type { ConversationTurn, TurnState } from "../hooks/useQueryFlow";
import { DebugPanel } from "./DebugPanel";
import { ErrorBanner } from "./ErrorBanner";
import { ResultsTable } from "./ResultsTable";
import { SqlPreview } from "./SqlPreview";

interface ChatTurnProps {
  turn: ConversationTurn;
  onRun: (turnId: string, sql: string, explanation: string, handEdited: boolean) => void;
  onAskAiToFix: (turnId: string) => void;
  onBackToEdit: (turnId: string) => void;
}

function extractDebug(state: TurnState): DebugInfo | undefined {
  switch (state.phase) {
    case "clarifying":
    case "unanswerable":
    case "proposalReady":
      return state.debug;
    default:
      return undefined;
  }
}

export function ChatTurn({ turn, onRun, onAskAiToFix, onBackToEdit }: ChatTurnProps) {
  const { state } = turn;
  const debugInfo = extractDebug(state);

  return (
    <div className="chat-turn" id={`turn-${turn.id}`}>
      <div className="chat-bubble chat-bubble-user">
        <span className="chat-role">You</span>
        <p>{turn.question}</p>
      </div>

      {turn.clarifications.map((c, i) => (
        <div key={i} className="chat-exchange">
          <div className="chat-bubble chat-bubble-assistant">
            <span className="chat-role">Assistant</span>
            <div className="plain-message">
              <p>{c.question}</p>
            </div>
          </div>
          <div className="chat-bubble chat-bubble-user">
            <span className="chat-role">You</span>
            <p>{c.answer}</p>
          </div>
        </div>
      ))}

      <div className="chat-bubble chat-bubble-assistant">
        <span className="chat-role">Assistant</span>

        {state.phase === "generating" && (
          <div className="status-inline">
            <span className="spinner" aria-hidden /> Thinking…
          </div>
        )}

        {state.phase === "clarifying" && (
          <div className="plain-message">
            <p>{state.clarifyingQuestion}</p>
          </div>
        )}

        {state.phase === "unanswerable" && (
          <div className="plain-message">
            <p>
              <strong>Can't answer that from this data.</strong>
            </p>
            <p>{state.reason}</p>
          </div>
        )}

        {state.phase === "proposalReady" && (
          <SqlPreview
            sql={state.sql}
            explanation={state.explanation}
            assumptions={state.assumptions}
            warnings={state.warnings}
            isRunning={false}
            onRun={(sql, handEdited) => onRun(turn.id, sql, state.explanation, handEdited)}
          />
        )}

        {state.phase === "proposalInvalid" && (
          <>
            <ErrorBanner
              title="The generated SQL didn't pass validation"
              message={state.message}
              details={state.details}
            />
            <SqlPreview
              sql={state.sql}
              explanation={state.explanation}
              isRunning={false}
              onRun={(sql) => onRun(turn.id, sql, state.explanation, true)}
            />
          </>
        )}

        {state.phase === "executing" && <SqlPreview sql={state.sql} isRunning onRun={() => undefined} />}

        {state.phase === "result" && (
          <>
            <SqlPreview
              sql={state.sql}
              explanation={state.explanation}
              isRunning={false}
              onRun={(sql, handEdited) => onRun(turn.id, sql, state.explanation, handEdited)}
            />
            <ResultsTable result={state.result} />
          </>
        )}

        {state.phase === "executionFailed" && (
          <ErrorBanner
            title="Query failed to run"
            message={state.message}
            onAskAiToFix={!state.handEdited ? () => onAskAiToFix(turn.id) : undefined}
            onEditSql={state.handEdited ? () => onBackToEdit(turn.id) : undefined}
          />
        )}

        {state.phase === "generateFailed" && <ErrorBanner title="Couldn't generate SQL" message={state.message} />}

        {debugInfo && <DebugPanel debug={debugInfo} />}
      </div>
    </div>
  );
}
