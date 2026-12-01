
import axios from "axios";

const api = axios.create({
  baseURL: "http://localhost:8000",
  withCredentials: true,
  headers: {
    "Content-Type": "application/json"
  }
});

// Handle authentication failures globally
api.interceptors.response.use(
  (response) => response,

  (error) => {
    if (error.response?.status === 401) {

      // Avoid repeatedly redirecting if already on the login flow
      const currentPath = window.location.pathname;

      if (
        currentPath !== "/login" &&
        !currentPath.startsWith("/auth/")
      ) {
        window.location.href = "http://localhost:8000/auth/login";
      }
    }

    return Promise.reject(error);
  }
);

export default api;
