import { useEffect, useRef } from "react";
import { ChatTurn } from "./components/ChatTurn";
import { ClarificationPrompt } from "./components/ClarificationPrompt";
import { HistoryPanel } from "./components/HistoryPanel";
import { QuestionInput } from "./components/QuestionInput";
import { SchemaExplorer } from "./components/SchemaExplorer";
import { useQueryFlow } from "./hooks/useQueryFlow";

export default function App() {
  const flow = useQueryFlow();
  const { turns, isBusy } = flow;
  const feedEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    feedEndRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [turns.length, turns[turns.length - 1]?.state.phase]);

  const scrollToTurn = (turnId: string) => {
    document.getElementById(`turn-${turnId}`)?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  const lastTurn = turns[turns.length - 1];
  const awaitingClarificationTurnId = lastTurn?.state.phase === "clarifying" ? lastTurn.id : null;

  return (
    <div className="chat-layout">
      <aside className="chat-sidebar">
        <HistoryPanel turns={turns} onSelect={scrollToTurn} />
        <SchemaExplorer />
      </aside>

      <div className="chat-main">
        <header className="app-header">
          <h1>NL → SQL Demo</h1>
          <p className="subtitle">
            Ask questions about a small e-commerce database in plain English. Every query is validated and shown to
            you before it runs.
          </p>
        </header>

        <div className="chat-feed">
          {turns.length === 0 && (
            <div className="chat-empty">
              <p>Ask a question about the store's data to get started.</p>
            </div>
          )}
          {turns.map((turn) => (
            <ChatTurn
              key={turn.id}
              turn={turn}
              onRun={flow.runSql}
              onAskAiToFix={flow.askAiToFix}
              onBackToEdit={flow.backToEdit}
            />
          ))}
          <div ref={feedEndRef} />
        </div>

        <div className="chat-composer">
          {awaitingClarificationTurnId ? (
            <ClarificationPrompt
              clarifyingQuestion={lastTurn.state.phase === "clarifying" ? lastTurn.state.clarifyingQuestion : ""}
              disabled={isBusy}
              onAnswer={(answer) => flow.answerClarification(awaitingClarificationTurnId, answer)}
            />
          ) : (
            <QuestionInput disabled={isBusy} onSubmit={flow.submitQuestion} />
          )}
        </div>
      </div>
    </div>
  );
}
