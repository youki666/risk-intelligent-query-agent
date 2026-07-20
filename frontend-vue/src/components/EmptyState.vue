<script setup lang="ts">
import { Database, Search, ShieldCheck } from "lucide-vue-next";

defineProps<{
  examples: string[];
}>();

const emit = defineEmits<{
  (e: "useExample", example: string): void;
}>();

const highlights = [
  { label: "混合检索", icon: Search },
  { label: "SQL 闭环", icon: Database },
  { label: "权限过滤", icon: ShieldCheck },
];

const techStack = [
  { label: "LangGraph", desc: "多智能体编排" },
  { label: "Qdrant", desc: "向量检索引擎" },
  { label: "Elasticsearch", desc: "全文检索" },
  { label: "BGE-Large-ZH", desc: "中文 Embedding" },
  { label: "MySQL", desc: "结构化元数据" },
  { label: "qwen-max", desc: "LLM 生成 SQL" },
];
</script>

<template>
  <div class="mx-auto flex min-h-full max-w-5xl flex-col justify-center px-4 py-12">
    <!-- 技术栈展示 -->
    <div class="mb-10">
      <div class="mb-4 text-center text-xs font-semibold uppercase tracking-[0.16em] text-ink/35">
        核心技术栈
      </div>
      <div class="flex flex-wrap justify-center gap-3">
        <div
          v-for="tech in techStack"
          :key="tech.label"
          class="flex items-center gap-2 border border-ink/10 bg-white/55 px-4 py-2.5"
        >
          <span class="text-sm font-semibold text-ink">{{ tech.label }}</span>
          <span class="text-xs text-ink/40">{{ tech.desc }}</span>
        </div>
      </div>
    </div>

    <!-- 能力亮点 -->
    <div class="grid gap-3 sm:grid-cols-3">
      <div v-for="item in highlights" :key="item.label" class="border border-ink/10 bg-white/55 px-4 py-4">
        <component :is="item.icon" class="mb-5 h-5 w-5 text-brass" />
        <div class="text-sm font-semibold text-ink">{{ item.label }}</div>
      </div>
    </div>

    <!-- 示例问题 -->
    <div class="mt-6 grid gap-3 md:grid-cols-2">
      <button
        v-for="example in examples"
        :key="example"
        type="button"
        @click="emit('useExample', example)"
        class="min-h-20 border border-ink/10 bg-[#fffaf1]/75 px-4 py-4 text-left text-[15px] leading-6 text-ink transition hover:-translate-y-0.5 hover:border-moss/35 hover:bg-white focus:outline-none focus:ring-2 focus:ring-moss/35"
      >
        {{ example }}
      </button>
    </div>
  </div>
</template>
