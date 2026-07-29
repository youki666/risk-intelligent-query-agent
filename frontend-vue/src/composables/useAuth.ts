import { ref } from "vue";

const token = ref(localStorage.getItem("access_token") || "");
const userId = ref(localStorage.getItem("user_id") || "");
const displayName = ref(localStorage.getItem("display_name") || "");

function getAuthHeaders(): Record<string, string> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
  };
  if (token.value) {
    headers["Authorization"] = `Bearer ${token.value}`;
  }
  return headers;
}

function logout() {
  localStorage.removeItem("access_token");
  localStorage.removeItem("user_id");
  localStorage.removeItem("display_name");
  token.value = "";
  userId.value = "";
  displayName.value = "";
}

function isAuthenticated(): boolean {
  return !!token.value;
}

export function useAuth() {
  return {
    token,
    userId,
    displayName,
    getAuthHeaders,
    logout,
    isAuthenticated,
  };
}
