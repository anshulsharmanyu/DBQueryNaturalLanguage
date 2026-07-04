/**
 * Describes the REST API contract served by ../../server (Python/FastAPI).
 * Previously shared with a Node backend via an npm workspace package; now
 * lives here since the client is the only TypeScript consumer.
 */

export interface ClarificationTurn {
  question: string;
  answer: string;
}

export interface GenerateRequest {
  question: string;
  clarifications?: ClarificationTurn[];
}

export interface GenerateReadyResponse {
  status: "ready";
  sql: string;
  explanation: string;
  assumptions: string[];
  warnings: string[];
  canRun: true;
  debug?: DebugInfo;
}

export interface GenerateNeedsClarificationResponse {
  status: "needs_clarification";
  clarifyingQuestion: string;
  debug?: DebugInfo;
}

export interface GenerateUnanswerableResponse {
  status: "unanswerable";
  unanswerableReason: string;
  debug?: DebugInfo;
}

export type GenerateResponse =
  | GenerateReadyResponse
  | GenerateNeedsClarificationResponse
  | GenerateUnanswerableResponse;

export interface DebugInfo {
  systemPrompt: string;
  schemaContext: string;
  rawModelJson: string;
  validationWarnings: string[];
}

export interface RetryRequest {
  question: string;
  previousSql: string;
  error: string;
}

export interface ExecuteRequest {
  sql: string;
}

export interface ExecuteResponse {
  columns: string[];
  rows: Record<string, unknown>[];
  rowCount: number;
  truncated: boolean;
  executionTimeMs: number;
}

export interface ApiErrorPayload {
  error: {
    message: string;
    details?: string[];
    stage?: "llm" | "validation" | "execution";
  };
}

export interface SchemaColumn {
  name: string;
  type: string;
  nullable: boolean;
  isPrimaryKey: boolean;
}

export interface SchemaForeignKey {
  column: string;
  referencesTable: string;
  referencesColumn: string;
}

export interface SchemaTable {
  name: string;
  columns: SchemaColumn[];
  foreignKeys: SchemaForeignKey[];
}

export interface SchemaDescription {
  tables: SchemaTable[];
}
