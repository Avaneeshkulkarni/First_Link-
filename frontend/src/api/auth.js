import apiClient from "./client";

export const authApi = {
  login: (payload) => apiClient.post("/auth/login", payload).then((r) => r.data),
  register: (payload) => apiClient.post("/auth/register", payload).then((r) => r.data),
  me: () => apiClient.get("/auth/me").then((r) => r.data),
};

export const usersApi = {
  list: (params) => apiClient.get("/users", { params }).then((r) => r.data),
  create: (payload) => apiClient.post("/users", payload).then((r) => r.data),
  roles: () => apiClient.get("/users/roles").then((r) => r.data),
  organization: () => apiClient.get("/users/organization").then((r) => r.data),
};
