<script setup lang="ts">
import { ref } from "vue";
import { useRouter } from "vue-router";
import { BarChart3, Eye, EyeOff, ShieldCheck } from "lucide-vue-next";

const router = useRouter();

const username = ref("");
const password = ref("");
const showPassword = ref(false);
const error = ref("");
const loading = ref(false);

async function handleLogin() {
  error.value = "";
  if (!username.value.trim() || !password.value) {
    error.value = "请输入用户名和密码";
    return;
  }

  loading.value = true;
  try {
    const resp = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        username: username.value.trim(),
        password: password.value,
      }),
    });

    if (!resp.ok) {
      const data = await resp.json().catch(() => ({}));
      error.value = data.detail || "用户名或密码错误";
      return;
    }

    const data = await resp.json();
    localStorage.setItem("access_token", data.access_token);
    localStorage.setItem("user_id", data.user_id);
    localStorage.setItem("display_name", data.display_name);
    await router.push({name: "home"});
  } catch {
    error.value = "无法连接服务器，请稍后重试";
  } finally {
    loading.value = false;
  }
}
</script>

<template>
  <div class="relative flex min-h-dvh items-center justify-center bg-parchment text-ink">
    <div class="pointer-events-none fixed inset-0 bg-[linear-gradient(90deg,rgba(32,32,29,0.045)_1px,transparent_1px),linear-gradient(rgba(32,32,29,0.035)_1px,transparent_1px)] bg-[size:48px_48px]" />
    <div class="pointer-events-none fixed inset-0 grain" />

    <div class="relative w-full max-w-md px-6">
      <div class="mb-10 text-center">
        <div class="mx-auto mb-4 grid h-14 w-14 place-items-center bg-ink text-parchment">
          <BarChart3 class="h-7 w-7" />
        </div>
        <h1 class="text-2xl font-semibold tracking-[0.02em]">智能风控取数系统</h1>
        <p class="mt-2 text-sm text-ink/50">Risk Intelligent Query Agent</p>
      </div>

      <form
        class="border border-ink/10 bg-white/75 p-8"
        @submit.prevent="handleLogin"
      >
        <div class="mb-5">
          <label class="mb-1.5 block text-xs font-semibold uppercase tracking-[0.12em] text-ink/55">
            用户名
          </label>
          <input
            v-model="username"
            type="text"
            autocomplete="username"
            placeholder="请输入用户名"
            class="w-full border border-ink/15 bg-white px-3 py-2.5 text-sm text-ink placeholder:text-ink/30 focus:border-moss focus:outline-none focus:ring-2 focus:ring-moss/20"
          />
        </div>

        <div class="mb-5">
          <label class="mb-1.5 block text-xs font-semibold uppercase tracking-[0.12em] text-ink/55">
            密码
          </label>
          <div class="relative">
            <input
              v-model="password"
              :type="showPassword ? 'text' : 'password'"
              autocomplete="current-password"
              placeholder="请输入密码"
              class="w-full border border-ink/15 bg-white px-3 py-2.5 pr-10 text-sm text-ink placeholder:text-ink/30 focus:border-moss focus:outline-none focus:ring-2 focus:ring-moss/20"
              @keydown.enter="handleLogin"
            />
            <button
              type="button"
              class="absolute right-2.5 top-1/2 -translate-y-1/2 text-ink/30 hover:text-ink/60"
              @click="showPassword = !showPassword"
            >
              <EyeOff v-if="showPassword" class="h-4 w-4" />
              <Eye v-else class="h-4 w-4" />
            </button>
          </div>
        </div>

        <div
          v-if="error"
          class="mb-4 border border-tomato/25 bg-tomato/5 px-3 py-2 text-sm text-tomato"
        >
          {{ error }}
        </div>

        <button
          type="submit"
          :disabled="loading"
          class="flex h-11 w-full items-center justify-center gap-2 bg-ink text-sm font-semibold text-parchment transition hover:bg-soot disabled:cursor-not-allowed disabled:bg-ink/35"
        >
          <ShieldCheck v-if="!loading" class="h-4 w-4" />
          <span v-if="loading" class="inline-block h-4 w-4 animate-spin rounded-full border-2 border-parchment/30 border-t-parchment" />
          {{ loading ? "登录中..." : "登录" }}
        </button>
      </form>

      <p class="mt-6 text-center text-xs text-ink/35">
        测试账号：zhangsan / lisi / wangwu，密码：risk123
      </p>
    </div>
  </div>
</template>
