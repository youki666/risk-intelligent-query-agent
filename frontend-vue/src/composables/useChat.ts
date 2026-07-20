import type { Ref } from "vue";
import { computed, ref } from "vue";
import type { AgentEvent, ChatMessage, StepState } from "../types/agent";
import { streamQuery } from "../lib/agentApi";
import { summarizeResult } from "../lib/format";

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

export function useChat(currentUser: Ref<{ id: string; name: string }>) {
  const messages = ref<ChatMessage[]>([]);
  const draft = ref("");
  const activeController = ref<AbortController | null>(null);

  const isStreaming = computed(() => activeController.value !== null);
  const canSubmit = computed(() => draft.value.trim().length > 0 && !isStreaming.value);
  const completedCount = computed(
    () => messages.value.filter((m) => m.role === "assistant" && m.status === "done").length,
  );

  function clearConversation() {
    if (isStreaming.value) return;
    messages.value = [];
    draft.value = "";
  }

  async function startQuery(rawQuery = draft.value) {
    const query = rawQuery.trim();
    if (!query || isStreaming.value) return;

    const userMessage: ChatMessage = {
      id: makeId(),
      role: "user",
      content: query,
      createdAt: Date.now(),
    };

    const assistantId = makeId();
    const assistantMessage: ChatMessage = {
      id: assistantId,
      role: "assistant",
      content: "正在连接问数智能体...",
      createdAt: Date.now(),
      status: "streaming",
      steps: [],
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
            content: event.status === "running" ? `正在执行：${event.step}` : message.content,
            steps: upsertStep(message.steps, event),
          };
        }

        if (event.type === "result") {
          return {
            ...message,
            status: "done",
            content: summarizeResult(event.data),
            result: event.data,
          };
        }

        if (event.type === "permission") {
          return {
            ...message,
            content: event.message,
          };
        }

        return {
          ...message,
          status: "error",
          content: "这次查询没有成功。",
          error: event.message,
        };
      });
    };

    try {
      await streamQuery(query, {
        signal: controller.signal,
        onEvent,
        userId: currentUser.value.id,
        userName: currentUser.value.name,
      });
      messages.value = messages.value.map((message) =>
        message.id === assistantId && message.status === "streaming"
          ? { ...message, status: "done", content: "流程已结束，后端未返回查询结果。" }
          : message,
      );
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
    }
  }

  function stopQuery() {
    activeController.value?.abort();
  }

  return {
    messages,
    draft,
    isStreaming,
    canSubmit,
    completedCount,
    startQuery,
    stopQuery,
    clearConversation,
  };
}
