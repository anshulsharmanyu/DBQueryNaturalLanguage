import { act, renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { useQueryFlow } from "./useQueryFlow";

vi.mock("../api/queryApi", () => ({
  generateSql: vi.fn(),
  retrySql: vi.fn(),
  executeSql: vi.fn(),
  ApiError: class ApiError extends Error {},
}));

import { executeSql, generateSql, retrySql } from "../api/queryApi";

const mockedGenerateSql = vi.mocked(generateSql);
const mockedRetrySql = vi.mocked(retrySql);
const mockedExecuteSql = vi.mocked(executeSql);

beforeEach(() => {
  vi.clearAllMocks();
});

describe("useQueryFlow", () => {
  it("starts with no turns and not busy", () => {
    const { result } = renderHook(() => useQueryFlow());
    expect(result.current.turns).toEqual([]);
    expect(result.current.isBusy).toBe(false);
  });

  it("creates a turn and resolves to proposalReady on a ready outcome", async () => {
    mockedGenerateSql.mockResolvedValue({
      status: "ready",
      sql: "SELECT 1",
      explanation: "explains it",
      assumptions: ["an assumption"],
      warnings: [],
      canRun: true,
    });

    const { result } = renderHook(() => useQueryFlow());

    await act(async () => {
      await result.current.submitQuestion("how many orders?");
    });

    expect(result.current.turns).toHaveLength(1);
    expect(result.current.turns[0].question).toBe("how many orders?");
    expect(result.current.turns[0].state.phase).toBe("proposalReady");
    expect(mockedGenerateSql).toHaveBeenCalledWith("how many orders?");
  });

  it("ignores blank questions", async () => {
    const { result } = renderHook(() => useQueryFlow());

    await act(async () => {
      await result.current.submitQuestion("   ");
    });

    expect(result.current.turns).toHaveLength(0);
    expect(mockedGenerateSql).not.toHaveBeenCalled();
  });

  it("is busy while generating and not busy once resolved", async () => {
    let resolveGenerate: (value: Awaited<ReturnType<typeof generateSql>>) => void = () => {};
    mockedGenerateSql.mockReturnValue(
      new Promise((resolve) => {
        resolveGenerate = resolve;
      })
    );

    const { result } = renderHook(() => useQueryFlow());

    act(() => {
      void result.current.submitQuestion("q");
    });

    await waitFor(() => expect(result.current.isBusy).toBe(true));

    await act(async () => {
      resolveGenerate({ status: "unanswerable", unanswerableReason: "nope" });
      await Promise.resolve();
    });

    await waitFor(() => expect(result.current.isBusy).toBe(false));
  });

  it("moves to unanswerable when the model declines", async () => {
    mockedGenerateSql.mockResolvedValue({ status: "unanswerable", unanswerableReason: "unrelated to this data" });

    const { result } = renderHook(() => useQueryFlow());
    await act(async () => {
      await result.current.submitQuestion("what's the weather?");
    });

    expect(result.current.turns[0].state).toMatchObject({
      phase: "unanswerable",
      reason: "unrelated to this data",
    });
  });

  it("moves to generateFailed when the API call throws", async () => {
    mockedGenerateSql.mockRejectedValue(new Error("network down"));

    const { result } = renderHook(() => useQueryFlow());
    await act(async () => {
      await result.current.submitQuestion("q");
    });

    expect(result.current.turns[0].state).toEqual({ phase: "generateFailed", message: "network down" });
  });

  it("moves to proposalInvalid on a validation_failed outcome", async () => {
    mockedGenerateSql.mockResolvedValue({
      status: "validation_failed",
      sql: "DROP TABLE customers",
      explanation: "bad",
      message: "Only SELECT statements are allowed",
    });

    const { result } = renderHook(() => useQueryFlow());
    await act(async () => {
      await result.current.submitQuestion("q");
    });

    expect(result.current.turns[0].state).toMatchObject({
      phase: "proposalInvalid",
      message: "Only SELECT statements are allowed",
    });
  });

  it("answerClarification appends the exchange and re-generates with full history", async () => {
    mockedGenerateSql.mockResolvedValueOnce({
      status: "needs_clarification",
      clarifyingQuestion: "By what metric?",
    });
    mockedGenerateSql.mockResolvedValueOnce({
      status: "ready",
      sql: "SELECT 1",
      explanation: "e",
      assumptions: [],
      warnings: [],
      canRun: true,
    });

    const { result } = renderHook(() => useQueryFlow());
    await act(async () => {
      await result.current.submitQuestion("top customers");
    });

    const turnId = result.current.turns[0].id;
    await act(async () => {
      await result.current.answerClarification(turnId, "by total spend");
    });

    expect(result.current.turns[0].clarifications).toEqual([
      { question: "By what metric?", answer: "by total spend" },
    ]);
    expect(result.current.turns[0].state.phase).toBe("proposalReady");
    expect(mockedGenerateSql).toHaveBeenLastCalledWith("top customers", [
      { question: "By what metric?", answer: "by total spend" },
    ]);
  });

  it("runSql transitions through executing to result on success", async () => {
    mockedGenerateSql.mockResolvedValue({
      status: "ready",
      sql: "SELECT 1",
      explanation: "e",
      assumptions: [],
      warnings: [],
      canRun: true,
    });
    mockedExecuteSql.mockResolvedValue({ columns: ["x"], rows: [{ x: 1 }], rowCount: 1, truncated: false, executionTimeMs: 2 });

    const { result } = renderHook(() => useQueryFlow());
    await act(async () => {
      await result.current.submitQuestion("q");
    });
    const turnId = result.current.turns[0].id;

    await act(async () => {
      await result.current.runSql(turnId, "SELECT 1", "e", false);
    });

    expect(result.current.turns[0].state).toMatchObject({ phase: "result" });
    if (result.current.turns[0].state.phase === "result") {
      expect(result.current.turns[0].state.result.rows).toEqual([{ x: 1 }]);
    }
  });

  it("runSql transitions to executionFailed on error, preserving handEdited flag", async () => {
    mockedGenerateSql.mockResolvedValue({
      status: "ready",
      sql: "SELECT 1",
      explanation: "e",
      assumptions: [],
      warnings: [],
      canRun: true,
    });
    mockedExecuteSql.mockRejectedValue(new Error("syntax error"));

    const { result } = renderHook(() => useQueryFlow());
    await act(async () => {
      await result.current.submitQuestion("q");
    });
    const turnId = result.current.turns[0].id;

    await act(async () => {
      await result.current.runSql(turnId, "SELECT bogus", "e", true);
    });

    expect(result.current.turns[0].state).toEqual({
      phase: "executionFailed",
      sql: "SELECT bogus",
      explanation: "e",
      message: "syntax error",
      handEdited: true,
    });
  });

  it("askAiToFix retries and resolves a fresh proposal", async () => {
    mockedGenerateSql.mockResolvedValue({
      status: "ready",
      sql: "SELECT 1",
      explanation: "e",
      assumptions: [],
      warnings: [],
      canRun: true,
    });
    mockedExecuteSql.mockRejectedValue(new Error("bad sql"));
    mockedRetrySql.mockResolvedValue({
      status: "ready",
      sql: "SELECT 2",
      explanation: "fixed",
      assumptions: [],
      warnings: [],
      canRun: true,
    });

    const { result } = renderHook(() => useQueryFlow());
    await act(async () => {
      await result.current.submitQuestion("q");
    });
    const turnId = result.current.turns[0].id;
    await act(async () => {
      await result.current.runSql(turnId, "SELECT 1", "e", false);
    });

    await act(async () => {
      await result.current.askAiToFix(turnId);
    });

    expect(mockedRetrySql).toHaveBeenCalledWith("q", "SELECT 1", "bad sql");
    expect(result.current.turns[0].state).toMatchObject({ phase: "proposalReady", sql: "SELECT 2" });
  });

  it("backToEdit returns a failed hand-edited turn to proposalReady", async () => {
    mockedGenerateSql.mockResolvedValue({
      status: "ready",
      sql: "SELECT 1",
      explanation: "e",
      assumptions: [],
      warnings: [],
      canRun: true,
    });
    mockedExecuteSql.mockRejectedValue(new Error("bad sql"));

    const { result } = renderHook(() => useQueryFlow());
    await act(async () => {
      await result.current.submitQuestion("q");
    });
    const turnId = result.current.turns[0].id;
    await act(async () => {
      await result.current.runSql(turnId, "SELECT broken", "e", true);
    });

    act(() => {
      result.current.backToEdit(turnId);
    });

    expect(result.current.turns[0].state).toMatchObject({ phase: "proposalReady", sql: "SELECT broken" });
  });
});
