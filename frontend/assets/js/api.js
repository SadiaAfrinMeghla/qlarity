/* Talks to the Qlarity backend. Every function returns data or throws an Error with a readable message. */
window.api = (() => {
  const BASE = "/api";

  async function request(method, path, body) {
    let response;
    try {
      response = await fetch(BASE + path, {
        method,
        headers: body ? { "Content-Type": "application/json" } : {},
        body: body ? JSON.stringify(body) : undefined,
      });
    } catch (e) {
      throw new Error("Cannot reach the server. Is it running?");
    }

    if (response.status === 204) return null;
    const data = await response.json().catch(() => null);

    if (!response.ok) {
      const detail = data && data.detail;
      // 409 / 404 send a text message; 422 sends a list of field errors.
      const message = Array.isArray(detail)
        ? detail.map((d) => d.msg).join(" ")
        : detail || "Something went wrong.";
      const error = new Error(message);
      error.status = response.status;
      throw error;
    }
    return data;
  }

  return {
    listProjects: () => request("GET", "/projects"),
    createProject: (data) => request("POST", "/projects", data),
    updateProject: (id, data) => request("PATCH", `/projects/${id}`, data),
    deleteProject: (id) => request("DELETE", `/projects/${id}`),
  };
})();
