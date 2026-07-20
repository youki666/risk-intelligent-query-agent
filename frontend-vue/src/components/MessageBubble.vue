<script setup lang="ts">
import { Bot, Copy, UserRound } from "lucide-vue-next";
import { ref } from "vue";
import { cn, formatTime, toClipboardText } from "../lib/format";
import type { ChatMessage } from "../types/agent";
import ResultTable from "./ResultTable.vue";
import StepRail from "./StepRail.vue";

const props = defineProps<{
  message: ChatMessage;
}>();

const copied = ref(false);

async function copy() {
  const text = props.message.result ? toClipboardText(props.message.result) : props.message.content;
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
          {{ message.error }}
        </div>

        <StepRail v-if="message.role !== 'user'" :steps="message.steps ?? []" />
        <ResultTable v-if="message.role !== 'user' && message.result !== undefined" :data="message.result" />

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
