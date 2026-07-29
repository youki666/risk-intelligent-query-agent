<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { Activity, BarChart3, Eraser, History, LogOut, MessageSquarePlus, Server, ShieldCheck, Trash2, UserRound } from "lucide-vue-next";
import Composer from "../components/Composer.vue";
import EmptyState from "../components/EmptyState.vue";
import MessageBubble from "../components/MessageBubble.vue";
import { useChat } from "../composables/useChat";
import { cn } from "../lib/format";

const router = useRouter();

const examples = [
  "查询北京中关村营业部近一周的大额卖出交易",
  "统计各营业部2026年7月的异常交易笔数",
  "查询高风险客户陈强的交易记录",
  "统计2026年7月各营业部的总成交金额，按金额从高到低排序",
];

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "Vite /api proxy";

const currentUser = computed(() => ({
  id: localStorage.getItem("user_id") || "",
  name: localStorage.getItem("display_name") || "",
}));

const {
  messages, draft, isStreaming, canSubmit, completedCount,
  currentSessionId, sessions,
  startQuery, stopQuery, clearConversation,
  loadSessions, newSession, switchSession, removeSession,
} = useChat(currentUser);

const scrollRef = ref<HTMLDivElement | null>(null);

onMounted(() => {
  const token = localStorage.getItem("access_token");
  if (!token) {
    router.push({ name: "login" });
    return;
  }
  loadSessions();
});

function handleLogout() {
  localStorage.removeItem("access_token");
  localStorage.removeItem("user_id");
  localStorage.removeItem("display_name");
  router.push({ name: "login" });
}

watch(
  () => messages.value,
  async () => {
    await nextTick();
    scrollRef.value?.scrollTo({
      top: scrollRef.value.scrollHeight,
      behavior: "smooth",
    });
  },
  { deep: true },
);

function onUseExample(example: string) {
  startQuery(example);
}
</script>

<template>
  <div class="h-dvh overflow-hidden bg-parchment text-ink">
    <div class="pointer-events-none fixed inset-0 bg-[linear-gradient(90deg,rgba(32,32,29,0.045)_1px,transparent_1px),linear-gradient(rgba(32,32,29,0.035)_1px,transparent_1px)] bg-[size:48px_48px]" />
    <div class="pointer-events-none fixed inset-0 grain" />

    <div class="relative grid h-full min-h-0 overflow-hidden lg:grid-cols-[300px_minmax(0,1fr)]">
      <!-- Sidebar -->
      <aside class="hidden min-h-0 border-r border-ink/10 bg-[#efe6d8]/85 backdrop-blur lg:flex lg:flex-col">
        <div class="border-b border-ink/10 px-5 py-5">
          <div class="flex items-center gap-3">
            <div class="grid h-10 w-10 place-items-center bg-ink text-parchment">
              <BarChart3 class="h-5 w-5" />
            </div>
            <div>
              <div class="text-base font-semibold tracking-[0.02em]">智能风控取数</div>
              <div class="text-xs text-ink/50">risk-query-agent</div>
            </div>
          </div>
        </div>

        <div class="min-h-0 flex-1 space-y-5 overflow-y-auto px-4 py-4">
          <button
            type="button"
            :disabled="isStreaming"
            @click="newSession"
            class="flex h-11 w-full items-center justify-center gap-2 bg-ink text-sm font-semibold text-parchment transition hover:bg-soot disabled:cursor-not-allowed disabled:bg-ink/35"
          >
            <MessageSquarePlus class="h-4 w-4" />
            新会话
          </button>

          <section>
            <div class="mb-2 flex items-center gap-2 px-1 text-xs font-semibold uppercase tracking-[0.16em] text-ink/45">
              <UserRound class="h-3.5 w-3.5" />
              当前用户
            </div>
            <div class="border border-ink/10 bg-white/65 px-3 py-2 text-sm text-ink">
              {{ currentUser.name || "未登录" }}
            </div>
            <div class="mt-2 space-y-1 px-1 text-xs text-ink/45">
              <div class="flex items-center gap-1">
                <ShieldCheck class="h-3 w-3 text-moss" />
                <span>ID: {{ currentUser.id }}</span>
              </div>
            </div>
            <button
              type="button"
              @click="handleLogout"
              class="mt-3 flex w-full items-center justify-center gap-1.5 border border-ink/10 bg-white/42 px-3 py-2 text-xs text-ink/55 transition hover:border-tomato/30 hover:text-tomato"
            >
              <LogOut class="h-3.5 w-3.5" />
              退出登录
            </button>
          </section>

          <!-- Session list -->
          <section v-if="sessions.length > 0">
            <div class="mb-2 flex items-center gap-2 px-1 text-xs font-semibold uppercase tracking-[0.16em] text-ink/45">
              <History class="h-3.5 w-3.5" />
              历史会话
            </div>
            <div class="space-y-1">
              <div
                v-for="session in sessions"
                :key="session.session_id"
                @click="switchSession(session.session_id)"
                :class="cn(
                  'flex items-center justify-between px-3 py-2 cursor-pointer text-sm transition',
                  currentSessionId === session.session_id
                    ? 'border border-moss/35 bg-moss/10 text-ink'
                    : 'border border-ink/5 bg-white/42 text-ink/65 hover:border-moss/20 hover:bg-white/65',
                )"
              >
                <div class="min-w-0 flex-1 truncate">{{ session.title || '(新会话)' }}</div>
                <button
                  type="button"
                  @click.stop="removeSession(session.session_id)"
                  class="ml-2 shrink-0 rounded p-1 text-ink/25 hover:text-tomato"
                  title="删除会话"
                >
                  <Trash2 class="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          </section>

          <section>
            <div class="mb-2 flex items-center gap-2 px-1 text-xs font-semibold uppercase tracking-[0.16em] text-ink/45">
              <MessageSquarePlus class="h-3.5 w-3.5" />
              样例
            </div>
            <div class="space-y-2">
              <button
                v-for="example in examples"
                :key="example"
                type="button"
                :disabled="isStreaming"
                @click="startQuery(example)"
                class="w-full border border-ink/10 bg-white/42 px-3 py-3 text-left text-sm leading-5 text-ink/75 transition hover:border-moss/35 hover:bg-white/75 disabled:cursor-not-allowed disabled:opacity-55"
              >
                {{ example }}
              </button>
            </div>
          </section>
        </div>

        <div class="border-t border-ink/10 p-4">
          <div class="grid gap-2 text-xs text-ink/55">
            <div class="flex items-center justify-between gap-3">
              <span class="inline-flex items-center gap-2">
                <Server class="h-3.5 w-3.5" />
                API
              </span>
              <span class="truncate font-mono">{{ API_BASE_URL }}</span>
            </div>
            <div class="flex items-center justify-between">
              <span class="inline-flex items-center gap-2">
                <Activity class="h-3.5 w-3.5" />
                完成
              </span>
              <span>{{ completedCount }}</span>
            </div>
          </div>
        </div>
      </aside>

      <!-- Main -->
      <main class="flex min-h-0 min-w-0 flex-col overflow-hidden">
        <header class="flex h-16 shrink-0 items-center justify-between border-b border-ink/10 bg-parchment/88 px-4 backdrop-blur lg:px-6">
          <div class="flex min-w-0 items-center gap-3">
            <div class="grid h-9 w-9 shrink-0 place-items-center bg-moss text-white lg:hidden">
              <BarChart3 class="h-4 w-4" />
            </div>
            <div class="min-w-0">
              <div class="truncate text-sm font-semibold text-ink">智能风控取数 Agent</div>
              <div class="truncate text-xs text-ink/45">FastAPI SSE / LangGraph</div>
            </div>
          </div>
          <button
            type="button"
            :disabled="messages.length === 0 || isStreaming"
            @click="clearConversation"
            :class="cn(
              'grid h-9 w-9 place-items-center rounded-full text-ink/55 transition hover:bg-ink/5 hover:text-ink disabled:cursor-not-allowed disabled:opacity-35',
            )"
            title="清空"
            aria-label="清空"
          >
            <Eraser class="h-4 w-4" />
          </button>
        </header>

        <div ref="scrollRef" class="min-h-0 flex-1 overflow-y-auto overscroll-contain">
          <EmptyState
            v-if="messages.length === 0"
            :examples="examples"
            @use-example="onUseExample"
          />
          <div v-else class="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-6 lg:px-8">
            <MessageBubble
              v-for="message in messages"
              :key="message.id"
              :message="message"
            />
          </div>
        </div>

        <div class="border-t border-ink/10 bg-[#efe6d8]/45 px-4 py-2 text-center text-xs text-ink/45">
          <span class="inline-flex items-center gap-2">
            <ShieldCheck class="h-3.5 w-3.5 text-moss" />
            {{ isStreaming ? "运行中" : "就绪" }}
          </span>
        </div>
        <Composer
          :model-value="draft"
          :disabled="!canSubmit"
          :is-streaming="isStreaming"
          @update:model-value="draft = $event"
          @submit="startQuery(draft)"
          @stop="stopQuery"
        />
      </main>
    </div>
  </div>
</template>
