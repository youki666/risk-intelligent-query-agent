import type { AgentEvent, SessionInfo } from "../types/agent";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, "") ?? "";

function getAuthHeaders(): Record<string, string> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
  };
  const token = localStorage.getItem("access_token");
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  return headers;
}

type QueryOptions = {
  signal?: AbortSignal;
  onEvent: (event: AgentEvent) => void;
  sessionId?: string;
};

export async function streamQuery(query: string, options: QueryOptions) {
  const headers: Record<string, string> = {
    ...getAuthHeaders(),
    Accept: "text/event-stream",
  };
  delete headers["Content-Type"];
  headers["Content-Type"] = "application/json";

  const body: Record<string, string> = { query };
  if (options.sessionId) {
    body["session_id"] = options.sessionId;
  }

  const response = await fetch(`${API_BASE_URL}/api/query`, {
    method: "POST",
    headers,
    body: JSON.stringify(body),
    signal: options.signal,
  });

  if (!response.ok) {
    if (response.status === 401) {
      localStorage.removeItem("access_token");
      window.location.hash = "#/login";
      throw new Error("登录已过期，请重新登录");
    }
    throw new Error(`接口请求失败：HTTP ${response.status}`);
  }

  if (!response.body) {
    throw new Error("浏览器未返回可读取的流式响应。");
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const chunks = buffer.split(/\n\n/);
    buffer = chunks.pop() ?? "";

    for (const chunk of chunks) {
      const event = parseSseChunk(chunk);
      if (event) {
        options.onEvent(event);
      }
    }
  }

  buffer += decoder.decode();
  const tail = parseSseChunk(buffer);
  if (tail) {
    options.onEvent(tail);
  }
}

function parseSseChunk(chunk: string): AgentEvent | null {
  const payload = chunk
    .split("\n")
    .filter((line) => line.startsWith("data:"))
    .map((line) => line.replace(/^data:\s?/, ""))
    .join("\n")
    .trim();

  if (!payload) return null;

  try {
    return JSON.parse(payload) as AgentEvent;
  } catch {
    return {
      type: "error",
      message: `无法解析后端事件：${payload}`,
    };
  }
}

async function handle401(response: Response) {
  if (response.status === 401) {
    localStorage.removeItem("access_token");
    window.location.hash = "#/login";
  }
}

export async function fetchSessions(): Promise<SessionInfo[]> {
  const resp = await fetch(`${API_BASE_URL}/api/sessions`, { headers: getAuthHeaders() });
  if (!resp.ok) {
    await handle401(resp);
    return [];
  }
  return resp.json();
}

export async function createSession(title?: string): Promise<SessionInfo> {
  const resp = await fetch(`${API_BASE_URL}/api/sessions`, {
    method: "POST",
    headers: getAuthHeaders(),
    body: JSON.stringify({ title: title || "" }),
  });
  return resp.json();
}

export async function deleteSession(sessionId: string): Promise<void> {
  await fetch(`${API_BASE_URL}/api/sessions/${sessionId}`, {
    method: "DELETE",
    headers: getAuthHeaders(),
  });
}

export async function fetchSessionHistory(sessionId: string): Promise<{
  session_id: string;
  messages: Array<{
    role: string;
    content: string;
    sql?: string;
    result_summary?: string;
    created_at: string;
  }>;
}> {
  const resp = await fetch(`${API_BASE_URL}/api/sessions/${sessionId}`, {
    headers: getAuthHeaders(),
  });
  return resp.json();
}
