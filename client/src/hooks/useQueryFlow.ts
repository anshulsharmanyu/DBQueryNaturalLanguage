import { useCallback, useState } from "react";
import type { DebugInfo, ExecuteResponse } from "../types/apiTypes";
import { ApiError, executeSql, generateSql, retrySql, type GenerateOutcome } from "../api/queryApi";

export interface ClarificationTurn {
  question: string;
  answer: string;
}

export type TurnState =
  | { phase: "generating" }
  | { phase: "clarifying"; clarifyingQuestion: string; debug?: DebugInfo }
  | { phase: "unanswerable"; reason: string; debug?: DebugInfo }
  | {
      phase: "proposalReady";
      sql: string;
      explanation: string;
      assumptions: string[];
      warnings: string[];
      debug?: DebugInfo;
    }
  | { phase: "proposalInvalid"; sql: string; explanation: string; message: string; details?: string[] }
  | { phase: "generateFailed"; message: string }
  | { phase: "executing"; sql: string }
  | { phase: "result"; sql: string; explanation: string; result: ExecuteResponse }
  | { phase: "executionFailed"; sql: string; explanation: string; message: string; handEdited: boolean };

export interface ConversationTurn {
  id: string;
  question: string;
  clarifications: ClarificationTurn[];
  state: TurnState;
  createdAt: number;
}

const MAX_TURNS = 50;

function errMessage(err: unknown): string {
  if (err instanceof ApiError) return err.message;
  if (err instanceof Error) return err.message;
  return "Something went wrong.";
}

function outcomeToState(outcome: GenerateOutcome): TurnState {
  if (outcome.status === "validation_failed") {
    return {
      phase: "proposalInvalid",
      sql: outcome.sql,
      explanation: outcome.explanation,
      message: outcome.message,
      details: outcome.details,
    };
  }
  if (outcome.status === "needs_clarification") {
    return { phase: "clarifying", clarifyingQuestion: outcome.clarifyingQuestion, debug: outcome.debug };
  }
  if (outcome.status === "unanswerable") {
    return { phase: "unanswerable", reason: outcome.unanswerableReason, debug: outcome.debug };
  }
  return {
    phase: "proposalReady",
    sql: outcome.sql,
    explanation: outcome.explanation,
    assumptions: outcome.assumptions,
    warnings: outcome.warnings,
    debug: outcome.debug,
  };
}

function makeId(): string {
  return `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

export function useQueryFlow() {
  const [turns, setTurns] = useState<ConversationTurn[]>([]);

  const updateTurn = useCallback((id: string, state: TurnState) => {
    setTurns((prev) => prev.map((t) => (t.id === id ? { ...t, state } : t)));
  }, []);

  const isBusy = turns.some((t) => t.state.phase === "generating" || t.state.phase === "executing");

  const submitQuestion = useCallback(async (rawQuestion: string) => {
    const trimmed = rawQuestion.trim();
    if (!trimmed) return;
    const id = makeId();
    const newTurn: ConversationTurn = {
      id,
      question: trimmed,
      clarifications: [],
      state: { phase: "generating" },
      createdAt: Date.now(),
    };
    setTurns((prev) => [...prev, newTurn].slice(-MAX_TURNS));
    try {
      updateTurn(id, outcomeToState(await generateSql(trimmed)));
    } catch (err) {
      updateTurn(id, { phase: "generateFailed", message: errMessage(err) });
    }
  }, [updateTurn]);

  const answerClarification = useCallback(
    async (turnId: string, answer: string) => {
      const turn = turns.find((t) => t.id === turnId);
      if (!turn || turn.state.phase !== "clarifying") return;
      const trimmedAnswer = answer.trim();
      if (!trimmedAnswer) return;
      const nextClarifications = [...turn.clarifications, { question: turn.state.clarifyingQuestion, answer: trimmedAnswer }];
      setTurns((prev) =>
        prev.map((t) => (t.id === turnId ? { ...t, clarifications: nextClarifications, state: { phase: "generating" } } : t))
      );
      try {
        updateTurn(turnId, outcomeToState(await generateSql(turn.question, nextClarifications)));
      } catch (err) {
        updateTurn(turnId, { phase: "generateFailed", message: errMessage(err) });
      }
    },
    [turns, updateTurn]
  );

  const runSql = useCallback(
    async (turnId: string, sql: string, explanation: string, handEdited: boolean) => {
      updateTurn(turnId, { phase: "executing", sql });
      try {
        const result = await executeSql(sql);
        updateTurn(turnId, { phase: "result", sql, explanation, result });
      } catch (err) {
        updateTurn(turnId, { phase: "executionFailed", sql, explanation, message: errMessage(err), handEdited });
      }
    },
    [updateTurn]
  );

  const askAiToFix = useCallback(
    async (turnId: string) => {
      const turn = turns.find((t) => t.id === turnId);
      if (!turn || turn.state.phase !== "executionFailed") return;
      const { sql, message } = turn.state;
      updateTurn(turnId, { phase: "generating" });
      try {
        updateTurn(turnId, outcomeToState(await retrySql(turn.question, sql, message)));
      } catch (err) {
        updateTurn(turnId, { phase: "generateFailed", message: errMessage(err) });
      }
    },
    [turns, updateTurn]
  );

  const backToEdit = useCallback(
    (turnId: string) => {
      const turn = turns.find((t) => t.id === turnId);
      if (!turn || turn.state.phase !== "executionFailed") return;
      updateTurn(turnId, {
        phase: "proposalReady",
        sql: turn.state.sql,
        explanation: turn.state.explanation,
        assumptions: [],
        warnings: [],
      });
    },
    [turns, updateTurn]
  );

  return {
    turns,
    isBusy,
    submitQuestion,
    answerClarification,
    runSql,
    askAiToFix,
    backToEdit,
  };
}
