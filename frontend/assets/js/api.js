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
      error.warnings = (data && data.warnings) || []; // flexible mode: problems the person may accept
      error.can_accept = !!(data && data.can_accept);
      throw error;
    }
    return data;
  }

  const accept = (yes) => (yes ? "?accept_warnings=true" : ""); // go ahead despite warnings (flexible mode)
  const feature = (yes, id) => (id ? `${yes ? "&" : "?"}feature_id=${id}` : ""); // make scenarios or test cases for one feature only

  return {
    listProjects: () => request("GET", "/projects"),
    createProject: (data) => request("POST", "/projects", data),
    updateProject: (id, data) => request("PATCH", `/projects/${id}`, data),
    deleteProject: (id) => request("DELETE", `/projects/${id}`),
    listFiles: (projectId) => request("GET", `/projects/${projectId}/files`),
    uploadFile: (projectId, file, featureIds) => {
      const form = new FormData();
      form.append("file", file);
      (featureIds || []).forEach((id) => form.append("feature_ids", id)); // none chosen = the project's first feature
      return request("POST", `/projects/${projectId}/files`, form);
    },
    deleteFile: (projectId, fileId) => request("DELETE", `/projects/${projectId}/files/${fileId}`),
    inputs: (projectId, output) => request("GET", `/projects/${projectId}/inputs/${output}`), // plan | scenarios | test-cases
    listFeatures: (projectId) => request("GET", `/projects/${projectId}/features`),
    addFeature: (projectId, name) => request("POST", `/projects/${projectId}/features`, { name }),
    renameFeature: (projectId, id, name) => request("PATCH", `/projects/${projectId}/features/${id}`, { name }),
    deleteFeature: (projectId, id) => request("DELETE", `/projects/${projectId}/features/${id}`),
    reorderFeatures: (projectId, ids) => request("PUT", `/projects/${projectId}/features/order`, { ids }),
    setFileFeatures: (projectId, fileId, featureIds) => request("PUT", `/projects/${projectId}/files/${fileId}/features`, { feature_ids: featureIds }),
    fileText: (projectId, fileId) => request("GET", `/projects/${projectId}/files/${fileId}/text`),
    runAnalysis: (projectId, pastedText, featureIds, templateId, notes) => request("POST", `/projects/${projectId}/analysis`, { pasted_text: pastedText || "", feature_ids: featureIds || [], template_id: templateId || null, notes: notes || "" }),
    listTemplates: () => request("GET", "/templates?kind=analysis"),
    createTemplate: (data) => request("POST", "/templates", { kind: "analysis", ...data }),
    updateTemplate: (id, data) => request("PATCH", `/templates/${id}`, data),
    deleteTemplate: (id) => request("DELETE", `/templates/${id}`),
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
    generatePlan: (projectId, notes, ok) => request("POST", `/projects/${projectId}/test-plan${accept(ok)}`, { notes: notes || "" }),
    updatePlanSection: (projectId, key, body) => request("PUT", `/projects/${projectId}/test-plan/sections/${key}`, { body }),
    approvePlan: (projectId, ok) => request("POST", `/projects/${projectId}/test-plan/approval${accept(ok)}`),
    scenarioVersions: (projectId) => request("GET", `/projects/${projectId}/scenarios/versions`),
    getScenarios: (projectId) => request("GET", `/projects/${projectId}/scenarios`),
    generateScenarios: (projectId, ok, featureId) => request("POST", `/projects/${projectId}/scenarios${accept(ok)}${feature(ok, featureId)}`),
    addScenario: (projectId, data) => request("POST", `/projects/${projectId}/scenarios/items`, data),
    updateScenario: (projectId, code, data) => request("PATCH", `/projects/${projectId}/scenarios/items/${code}`, data),
    deleteScenario: (projectId, code) => request("DELETE", `/projects/${projectId}/scenarios/items/${code}`),
    reviewScenarios: (projectId, ok) => request("POST", `/projects/${projectId}/scenarios/review${accept(ok)}`),
    approveScenarios: (projectId, ok) => request("POST", `/projects/${projectId}/scenarios/approval${accept(ok)}`),
    testCaseVersions: (projectId) => request("GET", `/projects/${projectId}/test-cases/versions`),
    getTestCases: (projectId) => request("GET", `/projects/${projectId}/test-cases`),
    generateTestCases: (projectId, ok, featureId) => request("POST", `/projects/${projectId}/test-cases${accept(ok)}${feature(ok, featureId)}`),
    addTestCase: (projectId, data) => request("POST", `/projects/${projectId}/test-cases/items`, data),
    updateTestCase: (projectId, code, data) => request("PATCH", `/projects/${projectId}/test-cases/items/${code}`, data),
    deleteTestCase: (projectId, code) => request("DELETE", `/projects/${projectId}/test-cases/items/${code}`),
    recordResult: (projectId, code, data) => request("PUT", `/projects/${projectId}/test-cases/items/${code}/result`, data),
    reviewTestCases: (projectId, ok) => request("POST", `/projects/${projectId}/test-cases/review${accept(ok)}`),
    approveTestCases: (projectId, ok) => request("POST", `/projects/${projectId}/test-cases/approval${accept(ok)}`),
    questionsExcelUrl: (projectId) => `${BASE}/projects/${projectId}/questions/export.xlsx`,
    testCasesExcelUrl: (projectId) => `${BASE}/projects/${projectId}/test-cases/export.xlsx`, // laid out in the project's format
    listFormats: () => request("GET", "/test-case-formats"),
    runTool: (tool, files, pastedText, name, formatId) => {
      const form = new FormData(); // one tool on its own: requirements in, its result out, no approvals
      (files || []).forEach((f) => form.append("files", f));
      form.append("pasted_text", pastedText || "");
      form.append("name", name || "");
      if (formatId) form.append("test_case_format_id", formatId);
      return request("POST", `/tools/${tool}/runs`, form);
    },
    moveRun: (projectId, name) => request("POST", `/tools/runs/${projectId}/move`, { name }),
    previewFormat: (file, sheet) => {
      const form = new FormData();
      form.append("file", file);
      if (sheet) form.append("sheet", sheet); // which sheet to read; default: the first
      return request("POST", "/test-case-formats/preview", form); // reads the sheet only: nothing is saved, no AI
    },
    createFormat: (data) => request("POST", "/test-case-formats", data),
    updateFormat: (id, data) => request("PATCH", `/test-case-formats/${id}`, data),
    deleteFormat: (id) => request("DELETE", `/test-case-formats/${id}`),
    previewTestCaseImport: (projectId, file) => {
      const form = new FormData();
      form.append("file", file);
      return request("POST", `/projects/${projectId}/test-cases/import/preview`, form); // reads the file only: nothing is saved, no AI
    },
    importTestCases: (projectId, file, plan) => {
      const form = new FormData(); // the same file again, with what the person confirmed in the preview
      form.append("file", file);
      form.append("plan", JSON.stringify(plan));
      return request("POST", `/projects/${projectId}/test-cases/import`, form);
    },
    questionsEmail: async (projectId) => {
      const response = await fetch(`${BASE}/projects/${projectId}/questions/export.txt`).catch(() => null);
      if (!response || !response.ok) throw new Error("Could not prepare the email. Is the server running?");
      return response.text();
    },
  };
})();
