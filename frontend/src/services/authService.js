
import api, { clearCsrfToken } from "./api";

export const getCurrentUser = async (signal) => {
  const response = await api.get("/auth/me", { signal, skipAuthRedirect: true, timeout: 10000 });
  return response.data;
};

export const logout = async () => {
  try {
    const response = await api.post("/auth/logout");
    return response.data;
  } finally {
    // Clear the cached CSRF token after logout.
    clearCsrfToken();
  }
};
