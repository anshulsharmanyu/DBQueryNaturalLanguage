import type { ApiErrorPayload, ExecuteResponse, GenerateResponse, SchemaDescription } from "../types/apiTypes";

export class ApiError extends Error {
  readonly details?: string[];
  readonly stage?: string;
  readonly status: number;

  constructor(status: number, payload: ApiErrorPayload) {
    super(payload.error.message);
    this.name = "ApiError";
    this.status = status;
    this.details = payload.error.details;
    this.stage = payload.error.stage;
  }
}

/** The 422 shape from /generate and /retry: SQL was proposed but failed validation even after one internal LLM retry. */
export interface ValidationFailedOutcome {
  status: "validation_failed";
  sql: string;
  explanation: string;
  message: string;
  details?: string[];
}

export type GenerateOutcome = GenerateResponse | ValidationFailedOutcome;

async function postGenerateLike(path: string, body: unknown): Promise<GenerateOutcome> {
  const res = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await res.json();

  if (res.status === 422) {
    return {
      status: "validation_failed",
      sql: data.sql ?? "",
      explanation: data.explanation ?? "",
      message: data.error?.message ?? "The generated SQL failed validation.",
      details: data.error?.details,
    };
  }
  if (!res.ok) {
    throw new ApiError(res.status, data as ApiErrorPayload);
  }
  return data as GenerateResponse;
}

export function generateSql(
  question: string,
  clarifications?: { question: string; answer: string }[]
): Promise<GenerateOutcome> {
  return postGenerateLike("/api/query/generate", { question, clarifications });
}

export function retrySql(question: string, previousSql: string, error: string): Promise<GenerateOutcome> {
  return postGenerateLike("/api/query/retry", { question, previousSql, error });
}

export async function executeSql(sql: string): Promise<ExecuteResponse> {
  const res = await fetch("/api/query/execute", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ sql }),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new ApiError(res.status, data as ApiErrorPayload);
  }
  return data as ExecuteResponse;
}

export async function getSchema(): Promise<SchemaDescription> {
  const res = await fetch("/api/schema");
  const data = await res.json();
  if (!res.ok) {
    throw new ApiError(res.status, data as ApiErrorPayload);
  }
  return data as SchemaDescription;
}
