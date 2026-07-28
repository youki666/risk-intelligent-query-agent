<script setup lang="ts">
import { Check, ChevronRight, LoaderCircle, Minus, X } from "lucide-vue-next";
import { computed } from "vue";
import type { ProgressStatus, StepState } from "../types/agent";

type FlowStatus = ProgressStatus;

const props = defineProps<{
  steps: StepState[];
}>();

const pipeline: (string | string[])[] = [
  "抽取关键词",
  "场景鉴权",
  ["召回字段信息", "召回字段取值", "召回指标信息", "召回风控实体"],
  "合并召回信息",
  "权限过滤",
  ["过滤表信息", "过滤指标信息"],
  "添加额外上下文",
  "生成SQL",
  "校验SQL",
  "校正SQL",
  "执行SQL",
  "权限结果校验",
];

const NODE_GAP = 28;

function statusFor(step: string): FlowStatus {
  const found = props.steps.find((s) => s.step === step);
  return found?.status ?? "pending";
}

function statusColor(status: FlowStatus) {
  if (status === "running") return { border: "#c9a039", bg: "#f9f2e0", text: "#3d3a2e", dot: "#c9a039" };
  if (status === "success") return { border: "#7a9e6b", bg: "#e8f2e3", text: "#3d3a2e", dot: "#7a9e6b" };
  if (status === "error") return { border: "#c7543e", bg: "#fbeae6", text: "#c7543e", dot: "#c7543e" };
  return { border: "#d4cfc8", bg: "#f8f6f1", text: "#b0a99e", dot: "#d4cfc8" };
}

const rows = computed(() => {
  const result: { steps: string[]; single: boolean }[] = [];
  for (const item of pipeline) {
    if (Array.isArray(item)) {
      result.push({ steps: item, single: false });
    } else {
      result.push({ steps: [item], single: true });
    }
  }
  return result;
});

const isBranch = (step: string) => step === "校正SQL";
</script>

<template>
  <section v-if="props.steps.length > 0" class="mt-4 border border-ink/10 bg-white/40 px-4 py-4 shadow-line">
    <div class="mb-4 flex items-center justify-between gap-3">
      <div class="text-sm font-semibold text-ink">执行流程</div>
      <div class="text-xs text-ink/45">LangGraph</div>
    </div>

    <div class="flex flex-col items-center py-2">
      <div v-for="(row, rowIdx) in rows" :key="rowIdx" class="flex flex-col items-center">
        <!-- Row of nodes -->
        <div class="flex items-center gap-3">
          <template v-if="row.single">
            <div
              class="flex items-center gap-2 border px-3 py-2 text-sm font-semibold transition shrink-0"
              :class="[isBranch(row.steps[0]) ? 'border-dashed' : '']"
              :style="{
                borderColor: statusColor(statusFor(row.steps[0])).border,
                backgroundColor: statusColor(statusFor(row.steps[0])).bg,
                color: statusColor(statusFor(row.steps[0])).text,
              }"
            >
              <span
                class="grid h-6 w-6 shrink-0 place-items-center rounded-full"
                :style="{
                  backgroundColor:
                    statusFor(row.steps[0]) === 'pending'
                      ? 'rgba(32,32,29,0.05)'
                      : statusColor(statusFor(row.steps[0])).dot + '22',
                  color: statusColor(statusFor(row.steps[0])).dot,
                }"
              >
                <LoaderCircle v-if="statusFor(row.steps[0]) === 'running'" class="h-3.5 w-3.5 animate-spin" />
                <Check v-else-if="statusFor(row.steps[0]) === 'success'" class="h-3.5 w-3.5" />
                <X v-else-if="statusFor(row.steps[0]) === 'error'" class="h-3.5 w-3.5" />
                <Minus v-else class="h-3.5 w-3.5" />
              </span>
              <span class="whitespace-nowrap text-xs">{{ row.steps[0] }}</span>
              <span v-if="isBranch(row.steps[0])" class="ml-auto text-[10px] opacity-50">条件</span>
            </div>
          </template>
          <template v-else>
            <template v-for="(step, si) in row.steps" :key="step">
              <div
                class="flex items-center gap-2 border px-3 py-2 text-sm font-semibold transition shrink-0"
                :style="{
                  borderColor: statusColor(statusFor(step)).border,
                  backgroundColor: statusColor(statusFor(step)).bg,
                  color: statusColor(statusFor(step)).text,
                }"
              >
                <span
                  class="grid h-6 w-6 shrink-0 place-items-center rounded-full"
                  :style="{
                    backgroundColor:
                      statusFor(step) === 'pending'
                        ? 'rgba(32,32,29,0.05)'
                        : statusColor(statusFor(step)).dot + '22',
                    color: statusColor(statusFor(step)).dot,
                  }"
                >
                  <LoaderCircle v-if="statusFor(step) === 'running'" class="h-3.5 w-3.5 animate-spin" />
                  <Check v-else-if="statusFor(step) === 'success'" class="h-3.5 w-3.5" />
                  <X v-else-if="statusFor(step) === 'error'" class="h-3.5 w-3.5" />
                  <Minus v-else class="h-3.5 w-3.5" />
                </span>
                <span class="whitespace-nowrap text-xs">{{ step }}</span>
              </div>
              <ChevronRight v-if="si < row.steps.length - 1" class="h-4 w-4 text-ink/15 shrink-0" />
            </template>
          </template>
        </div>

        <!-- Connector to next row -->
        <svg v-if="rowIdx < rows.length - 1" :width="20" :height="NODE_GAP + 8" class="shrink-0">
          <line x1="10" y1="0" x2="10" :y2="NODE_GAP + 2" stroke="#d4cfc8" stroke-width="1.5" />
          <polygon points="6,22 10,30 14,22" fill="#d4cfc8" />
        </svg>
      </div>
    </div>
  </section>
</template>
