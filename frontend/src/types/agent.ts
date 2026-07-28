/**
 * 智能体类型定义
 * 定义问数智能体前端使用的 SSE 事件、流程步骤和聊天消息类型
 */
export type ProgressStatus = "pending" | "running" | "success" | "error";

export type ProgressEvent = {
  type: "progress";
  step: string;
  status: ProgressStatus;
};

export type ResultEvent = {
  type: "result";
  data: unknown;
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
  sql_explanation: string;
  metric_explanation: string;
  result_explanation: string;
};

export type DoneEvent = {
  type: "done";
  rows: number;
  error: string;
  sql: string;
  content: string;
  result_sample: unknown[];
  steps: StepState[];
  explanation: ExplanationEvent | null;
};

export type AgentEvent =
  | ProgressEvent
  | ResultEvent
  | ErrorEvent
  | PermissionEvent
  | ExplanationEvent
  | DoneEvent;

export type StepState = {
  step: string;
  status: ProgressStatus;
  updatedAt: number;
};

export type Explanation = {
  sql_explanation: string;
  metric_explanation: string;
  result_explanation: string;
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
  /** 结果解释（来自 explanation 事件） */
  explanation?: Explanation;
  /** SQL 文本（来自 done 事件，用于历史回放） */
  sql?: string;
};
