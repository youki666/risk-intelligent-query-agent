<script setup lang="ts">
import { Bot, ChevronDown, Copy, UserRound } from "lucide-vue-next";
import { ref } from "vue";
import { cn, formatTime, toClipboardText } from "../lib/format";
import type { ChatMessage } from "../types/agent";
import ResultTable from "./ResultTable.vue";
import StepRail from "./StepRail.vue";

const props = defineProps<{
  message: ChatMessage;
}>();

const copied = ref(false);
const showExplanation = ref(true);
const showSql = ref(false);

async function copy() {
  const text = props.message.sql ? toClipboardText(props.message.sql) : props.message.content;
  await navigator.clipboard.writeText(text);
  copied.value = true;
  setTimeout(() => (copied.value = false), 1500);
}
</script>

<template>
  <article :class="cn('group flex gap-3', message.role === 'user' && 'justify-end')">
    <div v-if="message.role !== 'user'" class="mt-1 grid h-9 w-9 shrink-0 place-items-center rounded-full bg-ink text-parchment">
      <Bot class="h-4 w-4" />
    </div>

    <div :class="cn('max-w-[920px] flex-1', message.role === 'user' && 'flex max-w-[760px] justify-end')">
      <div
        :class="cn(
          'relative border px-5 py-4 shadow-line',
          message.role === 'user'
            ? 'border-ink/80 bg-ink text-parchment'
            : 'border-ink/10 bg-[#fffaf1]/78 text-ink backdrop-blur',
        )"
      >
        <div class="flex items-start justify-between gap-3">
          <p class="whitespace-pre-wrap text-[15px] leading-7">{{ message.content }}</p>
          <button
            v-if="message.role !== 'user' && message.status !== 'streaming'"
            type="button"
            @click="copy"
            class="shrink-0 rounded-full p-1.5 text-ink/45 opacity-0 outline-none transition hover:bg-ink/5 hover:text-ink focus:opacity-100 focus:ring-2 focus:ring-moss/40 group-hover:opacity-100"
            :title="copied ? '已复制' : '复制'"
            :aria-label="copied ? '已复制' : '复制'"
          >
            <Copy class="h-4 w-4" />
          </button>
        </div>

        <div
          v-if="message.error"
          class="mt-3 border border-tomato/30 bg-tomato/10 px-3 py-2 text-sm text-tomato"
        >
          查询未完全成功：{{ message.error }}
        </div>

        <!-- SQL (collapsible, for history messages) -->
        <div v-if="message.role !== 'user' && message.sql && message.status === 'done'" class="mt-3">
          <button
            type="button"
            @click="showSql = !showSql"
            class="flex items-center gap-2 text-xs font-semibold text-ink/50 hover:text-ink"
          >
            <ChevronDown :class="cn('h-3.5 w-3.5 transition', showSql ? 'rotate-180' : '')" />
            查看 SQL
          </button>
          <pre v-if="showSql" class="mt-2 overflow-x-auto border border-ink/10 bg-ink/5 px-3 py-2 text-xs leading-relaxed text-ink/70">{{ message.sql }}</pre>
        </div>

        <StepRail v-if="message.role !== 'user'" :steps="message.steps ?? []" />
        <ResultTable v-if="message.role !== 'user' && message.result !== undefined" :data="message.result" />

        <!-- Explanation Section -->
        <div v-if="message.role !== 'user' && message.explanation && message.status === 'done'" class="mt-4 space-y-3 border-t border-ink/10 pt-4">
          <button
            type="button"
            @click="showExplanation = !showExplanation"
            class="flex w-full items-center justify-between text-sm font-semibold text-ink/70 hover:text-ink"
          >
            <span>查询解释</span>
            <ChevronDown :class="cn('h-4 w-4 transition', showExplanation ? 'rotate-180' : '')" />
          </button>
          <div v-if="showExplanation" class="space-y-3">
            <details v-if="message.explanation.sql_explanation" class="group" open>
              <summary class="cursor-pointer text-sm font-semibold text-moss">SQL 解释</summary>
              <p class="mt-2 text-sm leading-relaxed text-ink/65">{{ message.explanation.sql_explanation }}</p>
            </details>
            <details v-if="message.explanation.metric_explanation" class="group" open>
              <summary class="cursor-pointer text-sm font-semibold text-moss">指标定义</summary>
              <p class="mt-2 text-sm leading-relaxed text-ink/65">{{ message.explanation.metric_explanation }}</p>
            </details>
            <details v-if="message.explanation.result_explanation" class="group" open>
              <summary class="cursor-pointer text-sm font-semibold text-moss">结果解释</summary>
              <p class="mt-2 text-sm leading-relaxed text-ink/65">{{ message.explanation.result_explanation }}</p>
            </details>
          </div>
        </div>

        <div
          :class="cn('mt-3 text-xs', message.role === 'user' ? 'text-parchment/55' : 'text-ink/45')"
        >
          {{ formatTime(message.createdAt) }}
        </div>
      </div>
    </div>

    <div v-if="message.role === 'user'" class="mt-1 grid h-9 w-9 shrink-0 place-items-center rounded-full bg-moss text-white">
      <UserRound class="h-4 w-4" />
    </div>
  </article>
</template>
