export type ProgressStatus = "pending" | "running" | "success" | "error";

export type ProgressEvent = {
  type: "progress";
  step: string;
  status: ProgressStatus;
};

export type ResultEvent = {
  type: "result";
  data: unknown;
  sql?: string;
};

export type ErrorEvent = {
  type: "error";
  message: string;
};

export type PermissionEvent = {
  type: "permission";
  scene: string;
  user_roles: string[];
  branch_ids: string[];
  message: string;
};

export type ExplanationEvent = {
  type: "explanation";
  sql_explanation?: string;
  metric_explanation?: string;
  result_explanation?: string;
};

export type DoneEvent = {
  type: "done";
  rows: number;
  error: string;
  sql: string;
  content: string;
  result_sample: unknown[];
  steps: { step: string; status: string }[];
  explanation: ExplanationEvent | null;
};

export type AgentEvent = ProgressEvent | ResultEvent | ErrorEvent | PermissionEvent | ExplanationEvent | DoneEvent;

export type StepState = {
  step: string;
  status: ProgressStatus;
  updatedAt: number;
};

export type Explanation = {
  sql_explanation?: string;
  metric_explanation?: string;
  result_explanation?: string;
};

export type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  createdAt: number;
  status?: "streaming" | "done" | "error";
  steps?: StepState[];
  result?: unknown;
  error?: string;
  explanation?: Explanation;
  sessionId?: string;
  sql?: string;
  resultSummary?: string;
};

export type SessionInfo = {
  session_id: string;
  title: string;
  created_at: string;
  updated_at: string;
  message_count: number;
};
