
import axios from "axios";

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "/api/v1",

  timeout: 15000,

  headers: {
    Accept: "application/json",
    "Content-Type": "application/json",
  },
});

api.interceptors.response.use(
  (response) => response,

  (error) => {
    if (axios.isCancel(error)) {
      return Promise.reject(error);
    }

    if (!error.response) {
      return Promise.reject(
        new Error("Unable to connect to the Celeris backend.")
      );
    }

    const detail = error.response.data?.detail;

    const message =
      typeof detail === "string"
        ? detail
        : error.message || "An unexpected API error occurred.";

    return Promise.reject(new Error(message));
  }
);

export default api;
