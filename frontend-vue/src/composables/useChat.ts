import type { Ref } from "vue";
import { computed, ref } from "vue";
import type { AgentEvent, ChatMessage, Explanation, ProgressStatus, SessionInfo, StepState } from "../types/agent";
import { createSession, deleteSession, fetchSessionHistory, fetchSessions, streamQuery } from "../lib/agentApi";

function makeId() {
  return crypto.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function upsertStep(steps: StepState[] = [], event: Extract<AgentEvent, { type: "progress" }>) {
  const next = steps.filter((item) => item.step !== event.step);
  next.push({
    step: event.step,
    status: event.status,
    updatedAt: Date.now(),
  });
  return next;
}

function parseMysqlDatetime(dt: string): number {
  if (!dt) return 0;
  const iso = dt.replace(" ", "T");
  const ms = Date.parse(iso);
  return Number.isNaN(ms) ? 0 : ms;
}

function historyToMessage(msg: {
  role: string;
  content: string;
  sql?: string;
  result_summary?: string;
  created_at: string;
}): ChatMessage {
  let result: unknown = undefined;
  let resultSummary: string | undefined = undefined;
  let steps: StepState[] | undefined = undefined;
  let explanation: Explanation | undefined = undefined;
  let error: string | undefined = undefined;

  if (msg.result_summary) {
    try {
      const parsed = JSON.parse(msg.result_summary);
      resultSummary = msg.result_summary;
      if (parsed.result_sample && Array.isArray(parsed.result_sample) && parsed.result_sample.length > 0) {
        result = parsed.result_sample;
      }
      if (parsed.steps && Array.isArray(parsed.steps)) {
        steps = parsed.steps.map((s: { step: string; status: string }) => ({
          step: s.step,
          status: s.status as ProgressStatus,
          updatedAt: 0,
        }));
      }
      if (parsed.explanation && typeof parsed.explanation === "object") {
        explanation = {
          sql_explanation: parsed.explanation.sql_explanation,
          metric_explanation: parsed.explanation.metric_explanation,
          result_explanation: parsed.explanation.result_explanation,
        };
      }
      if (parsed.error) {
        error = parsed.error;
      }
    } catch {
      // not valid JSON, ignore
    }
  }

  return {
    id: makeId(),
    role: msg.role as "user" | "assistant",
    content: msg.content,
    createdAt: parseMysqlDatetime(msg.created_at),
    status: error ? "error" : "done",
    sql: msg.sql || undefined,
    result,
    resultSummary,
    steps,
    explanation,
    error,
  };
}

export function useChat(currentUser: Ref<{ id: string; name: string }>) {
  const messages = ref<ChatMessage[]>([]);
  const draft = ref("");
  const activeController = ref<AbortController | null>(null);
  const currentSessionId = ref<string | null>(null);
  const sessions = ref<SessionInfo[]>([]);

  const messageCache = new Map<string, ChatMessage[]>();

  const isStreaming = computed(() => activeController.value !== null);
  const canSubmit = computed(() => draft.value.trim().length > 0 && !isStreaming.value);
  const completedCount = computed(
    () => messages.value.filter((m) => m.role === "assistant" && m.status === "done").length,
  );

  async function loadSessions() {
    try {
      sessions.value = await fetchSessions();
    } catch {
      sessions.value = [];
    }
  }

  function clearConversation() {
    if (isStreaming.value) return;
    if (currentSessionId.value) {
      messageCache.delete(currentSessionId.value);
    }
    messages.value = [];
    draft.value = "";
    currentSessionId.value = null;
  }

  async function ensureSession(): Promise<string> {
    if (currentSessionId.value) return currentSessionId.value;
    try {
      const session = await createSession();
      currentSessionId.value = session.session_id;
      await loadSessions();
      return session.session_id;
    } catch {
      return "";
    }
  }

  async function startQuery(rawQuery = draft.value) {
    const query = rawQuery.trim();
    if (!query || isStreaming.value) return;

    const sessionId = await ensureSession();

    const userMessage: ChatMessage = {
      id: makeId(),
      role: "user",
      content: query,
      createdAt: Date.now(),
      sessionId: sessionId || undefined,
    };

    const assistantId = makeId();
    const assistantMessage: ChatMessage = {
      id: assistantId,
      role: "assistant",
      content: "正在连接问数智能体...",
      createdAt: Date.now(),
      status: "streaming",
      steps: [],
      sessionId: sessionId || undefined,
    };

    const controller = new AbortController();
    activeController.value = controller;
    draft.value = "";
    messages.value = [...messages.value, userMessage, assistantMessage];

    const onEvent = (event: AgentEvent) => {
      if (controller.signal.aborted) return;
      messages.value = messages.value.map((message) => {
        if (message.id !== assistantId) return message;

        if (event.type === "progress") {
          return {
            ...message,
            content: event.status === "running"
              ? `正在执行：${event.step}`
              : event.status === "success"
                ? `${event.step}完成`
                : message.content,
            steps: upsertStep(message.steps, event),
          };
        }

        if (event.type === "result") {
          return {
            ...message,
            result: event.data,
            sql: event.sql || message.sql,
          };
        }

        if (event.type === "explanation") {
          const explanation: Explanation = {
            sql_explanation: event.sql_explanation,
            metric_explanation: event.metric_explanation,
            result_explanation: event.result_explanation,
          };
          return { ...message, explanation };
        }

        if (event.type === "permission") {
          return {
            ...message,
            content: event.message,
          };
        }

        if (event.type === "error") {
          return {
            ...message,
            status: "error",
            content: "这次查询没有成功。",
            error: event.message,
          };
        }

        if (event.type === "done") {
          return {
            ...message,
            status: "done",
            content: event.content || message.content,
            sql: event.sql || message.sql,
            steps: event.steps?.length ? event.steps.map((s) => ({
              step: s.step,
              status: s.status as ProgressStatus,
              updatedAt: 0,
            })) : message.steps,
          };
        }

        return message;
      });
    };

    try {
      await streamQuery(query, {
        signal: controller.signal,
        onEvent,
        sessionId: sessionId || undefined,
      });
      messages.value = messages.value.map((message) =>
        message.id === assistantId && message.status === "streaming"
          ? { ...message, status: "done", content: "流程已结束。" }
          : message,
      );
      await loadSessions();
    } catch (error) {
      const isAbort = error instanceof DOMException && error.name === "AbortError";
      messages.value = messages.value.map((message) =>
        message.id === assistantId
          ? {
              ...message,
              status: isAbort ? "done" : "error",
              content: isAbort ? "已停止本次查询。" : "无法连接问数接口。",
              steps: isAbort
                ? message.steps?.map((s) =>
                    s.status === "running" ? { ...s, status: "pending" as const } : s,
                  )
                : message.steps,
              error: isAbort ? undefined : error instanceof Error ? error.message : String(error),
            }
          : message,
      );
    } finally {
      activeController.value = null;
      if (currentSessionId.value) {
        messageCache.set(currentSessionId.value, [...messages.value]);
      }
    }
  }

  function stopQuery() {
    activeController.value?.abort();
  }

  async function newSession() {
    if (currentSessionId.value && messages.value.length > 0) {
      messageCache.set(currentSessionId.value, [...messages.value]);
    }
    try {
      const session = await createSession();
      currentSessionId.value = session.session_id;
      messages.value = [];
      draft.value = "";
      await loadSessions();
    } catch {
      currentSessionId.value = null;
      messages.value = [];
    }
  }

  async function switchSession(sessionId: string) {
    if (sessionId === currentSessionId.value) {
      return;
    }

    if (currentSessionId.value) {
      messageCache.set(currentSessionId.value, [...messages.value]);
    }

    currentSessionId.value = sessionId;

    if (messageCache.has(sessionId)) {
      messages.value = messageCache.get(sessionId)!;
      return;
    }

    try {
      const history = await fetchSessionHistory(sessionId);
      if (history.messages && history.messages.length > 0) {
        const mapped = history.messages.map(historyToMessage);
        messages.value = mapped;
        messageCache.set(sessionId, mapped);
        return;
      }
    } catch {
      // ignore
    }
    messages.value = [];
  }

  async function removeSession(sessionId: string) {
    try {
      await deleteSession(sessionId);
      messageCache.delete(sessionId);
      if (currentSessionId.value === sessionId) {
        currentSessionId.value = null;
        messages.value = [];
      }
      await loadSessions();
    } catch {
      // ignore
    }
  }

  return {
    messages,
    draft,
    isStreaming,
    canSubmit,
    completedCount,
    currentSessionId,
    sessions,
    startQuery,
    stopQuery,
    clearConversation,
    loadSessions,
    newSession,
    switchSession,
    removeSession,
  };
}
