
import api, { clearCsrfToken } from "./api";

export const getCurrentUser = async () => {
  const response = await api.get("/auth/me");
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
