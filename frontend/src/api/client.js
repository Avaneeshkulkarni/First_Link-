import axios from "axios";

const baseURL = import.meta.env.VITE_API_BASE_URL || "/api/v1";

const apiClient = axios.create({
  baseURL,
  headers: {
    "Content-Type": "application/json",
  },
});

apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem("dm_access_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

function clearSessionAndRedirect() {
  localStorage.removeItem("dm_access_token");
  localStorage.removeItem("dm_refresh_token");
  localStorage.removeItem("dm_user");
  if (window.location.pathname !== "/login") {
    window.location.href = "/login";
  }
}

apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    const status = error.response?.status;
    const isAuthEndpoint =
      originalRequest?.url?.includes("/auth/login") ||
      originalRequest?.url?.includes("/auth/register") ||
      originalRequest?.url?.includes("/auth/refresh");

    if (status === 401 && !isAuthEndpoint && !originalRequest._retry) {
      originalRequest._retry = true;
      const refreshToken = localStorage.getItem("dm_refresh_token");
      if (refreshToken) {
        try {
          const { data } = await axios.post(`${baseURL}/auth/refresh`, {
            refresh_token: refreshToken,
          });
          localStorage.setItem("dm_access_token", data.access_token);
          localStorage.setItem("dm_refresh_token", data.refresh_token);
          localStorage.setItem("dm_user", JSON.stringify(data.user));
          originalRequest.headers.Authorization = `Bearer ${data.access_token}`;
          return apiClient(originalRequest);
        } catch {
          clearSessionAndRedirect();
        }
      } else {
        clearSessionAndRedirect();
      }
    }

    const apiError = error.response?.data?.error;
    if (apiError) {
      return Promise.reject(new Error(apiError.message || "Request failed"));
    }
    return Promise.reject(error);
  }
);

export default apiClient;
