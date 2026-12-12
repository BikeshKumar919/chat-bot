
import axios from "axios";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL,
  withCredentials: true,
  headers: {
    "Content-Type": "application/json"
  }
});

// Store CSRF token in memory, not localStorage.
let csrfToken = null;
let csrfTokenPromise = null;

export const clearCsrfToken = () => {
  csrfToken = null;
  csrfTokenPromise = null;
};

// Handle authentication failures globally.
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401 && !error.config?.skipAuthRedirect) {
      const currentPath = window.location.pathname;

      if (
        currentPath !== "/login" &&
        !currentPath.startsWith("/auth/")
      ) {
        window.location.href = `${import.meta.env.VITE_API_BASE_URL}/auth/login`;
      }
    }

    return Promise.reject(error);
  }
);

// Attach CSRF token to state-changing requests.
api.interceptors.request.use(async (config) => {
  const method = (config.method || "get").toLowerCase();

  const requiresCsrf = [
    "post",
    "put",
    "patch",
    "delete"
  ].includes(method);

  if (!requiresCsrf) {
    return config;
  }

  // Fetch the token only once and reuse it.
  if (!csrfToken) {
    if (!csrfTokenPromise) {
      csrfTokenPromise = api
        .get("/auth/csrf")
        .then((response) => {
          csrfToken = response.data.csrf_token;
          return csrfToken;
        })
        .finally(() => {
          csrfTokenPromise = null;
        });
    }

    await csrfTokenPromise;
  }

  config.headers["X-CSRF-Token"] = csrfToken;

  return config;
});

export default api;
