/* Talks to the Qlarity backend. Every function returns data or throws an Error with a readable message. */
window.api = (() => {
  const BASE = "/api";

  async function request(method, path, body) {
    let response;
    try {
      const isForm = body instanceof FormData; // file uploads are sent as a form, not JSON
      response = await fetch(BASE + path, {
        method,
        headers: body && !isForm ? { "Content-Type": "application/json" } : {},
        body: isForm ? body : body ? JSON.stringify(body) : undefined,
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
    listFiles: (projectId) => request("GET", `/projects/${projectId}/files`),
    uploadFile: (projectId, file) => {
      const form = new FormData();
      form.append("file", file);
      return request("POST", `/projects/${projectId}/files`, form);
    },
    deleteFile: (projectId, fileId) => request("DELETE", `/projects/${projectId}/files/${fileId}`),
    fileText: (projectId, fileId) => request("GET", `/projects/${projectId}/files/${fileId}/text`),
    runAnalysis: (projectId, pastedText) => request("POST", `/projects/${projectId}/analysis`, { pasted_text: pastedText || "" }),
    latestAnalysis: (projectId) => request("GET", `/projects/${projectId}/analysis`),
    listRequirements: (projectId) => request("GET", `/projects/${projectId}/requirements`),
    addRequirement: (projectId, data) => request("POST", `/projects/${projectId}/requirements`, data),
    updateRequirement: (projectId, code, data) => request("PATCH", `/projects/${projectId}/requirements/${code}`, data),
    deleteRequirement: (projectId, code) => request("DELETE", `/projects/${projectId}/requirements/${code}`),
    listQuestions: (projectId) => request("GET", `/projects/${projectId}/questions`),
    answerQuestion: (projectId, code, answer) => request("PUT", `/projects/${projectId}/questions/${code}/answer`, { answer }),
    reopenQuestion: (projectId, code) => request("POST", `/projects/${projectId}/questions/${code}/reopen`),
    approvalStatus: (projectId) => request("GET", `/projects/${projectId}/requirements/approval`),
    approveRequirements: (projectId) => request("POST", `/projects/${projectId}/requirements/approval`),
    reopenRequirements: (projectId) => request("DELETE", `/projects/${projectId}/requirements/approval`),
    planVersions: (projectId) => request("GET", `/projects/${projectId}/test-plan/versions`),
    getPlan: (projectId) => request("GET", `/projects/${projectId}/test-plan`),
    generatePlan: (projectId, notes) => request("POST", `/projects/${projectId}/test-plan`, { notes: notes || "" }),
    updatePlanSection: (projectId, key, body) => request("PUT", `/projects/${projectId}/test-plan/sections/${key}`, { body }),
    approvePlan: (projectId) => request("POST", `/projects/${projectId}/test-plan/approval`),
    scenarioVersions: (projectId) => request("GET", `/projects/${projectId}/scenarios/versions`),
    getScenarios: (projectId) => request("GET", `/projects/${projectId}/scenarios`),
    generateScenarios: (projectId) => request("POST", `/projects/${projectId}/scenarios`),
    addScenario: (projectId, data) => request("POST", `/projects/${projectId}/scenarios/items`, data),
    updateScenario: (projectId, code, data) => request("PATCH", `/projects/${projectId}/scenarios/items/${code}`, data),
    deleteScenario: (projectId, code) => request("DELETE", `/projects/${projectId}/scenarios/items/${code}`),
    reviewScenarios: (projectId) => request("POST", `/projects/${projectId}/scenarios/review`),
    approveScenarios: (projectId) => request("POST", `/projects/${projectId}/scenarios/approval`),
    testCaseVersions: (projectId) => request("GET", `/projects/${projectId}/test-cases/versions`),
    getTestCases: (projectId) => request("GET", `/projects/${projectId}/test-cases`),
    generateTestCases: (projectId) => request("POST", `/projects/${projectId}/test-cases`),
    addTestCase: (projectId, data) => request("POST", `/projects/${projectId}/test-cases/items`, data),
    updateTestCase: (projectId, code, data) => request("PATCH", `/projects/${projectId}/test-cases/items/${code}`, data),
    deleteTestCase: (projectId, code) => request("DELETE", `/projects/${projectId}/test-cases/items/${code}`),
    recordResult: (projectId, code, data) => request("PUT", `/projects/${projectId}/test-cases/items/${code}/result`, data),
    reviewTestCases: (projectId) => request("POST", `/projects/${projectId}/test-cases/review`),
    approveTestCases: (projectId) => request("POST", `/projects/${projectId}/test-cases/approval`),
    questionsExcelUrl: (projectId) => `${BASE}/projects/${projectId}/questions/export.xlsx`,
    questionsEmail: async (projectId) => {
      const response = await fetch(`${BASE}/projects/${projectId}/questions/export.txt`).catch(() => null);
      if (!response || !response.ok) throw new Error("Could not prepare the email. Is the server running?");
      return response.text();
    },
  };
})();
