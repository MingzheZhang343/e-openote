/* API client wrapper for e-openote local FastAPI backend */
window.EOpenoteAPI = (() => {
  async function request(url, opts = {}) {
    const res = await fetch(url, opts);
    if (!res.ok) {
      let msg = `${res.status} ${res.statusText}`;
      try {
        const body = await res.json();
        if (body && body.detail) msg = body.detail;
      } catch (_) {}
      throw new Error(msg);
    }
    const ct = res.headers.get("content-type") || "";
    if (ct.includes("application/json")) return res.json();
    return res.text();
  }

  return {
    health: () => request("/api/health"),
    listExperiments: () => request("/api/experiments"),
    getExperiment: (id) => request(`/api/experiments/${encodeURIComponent(id)}`),
    createExperiment: (exp) =>
      request("/api/experiments", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(exp),
      }),
    updateExperiment: (id, exp) =>
      request(`/api/experiments/${encodeURIComponent(id)}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(exp),
      }),
    deleteExperiment: (id) =>
      request(`/api/experiments/${encodeURIComponent(id)}`, { method: "DELETE" }),
    duplicateExperiment: (id) =>
      request(`/api/experiments/${encodeURIComponent(id)}/duplicate`, { method: "POST" }),
    recalculate: (exp) =>
      request("/api/stoichiometry/calculate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(exp),
      }),
    searchReagents: (q, category = "") =>
      request(`/api/reagents?q=${encodeURIComponent(q)}&category=${encodeURIComponent(category)}`),
    parseChem: (payload) =>
      request("/api/chem/parse", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }),
    resolveChem: (query) =>
      request("/api/chem/resolve", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query }),
      }),
    saveCustomReagent: (payload) =>
      request("/api/reagents/custom", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }),
    uploadCdxml: (file) => {
      const fd = new FormData();
      fd.append("file", file);
      return request("/api/chem/upload-cdxml", { method: "POST", body: fd });
    },
    reactionSvg: (payload) =>
      request("/api/chem/reaction-svg", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }),
    saveTlcSvg: (expId, plateId, svg) =>
      request(`/api/experiments/${encodeURIComponent(expId)}/tlc/${encodeURIComponent(plateId)}/svg`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ svg }),
      }),
    uploadAttachment: (expId, file, category, notes) => {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("category", category);
      fd.append("notes", notes || "");
      return request(`/api/experiments/${encodeURIComponent(expId)}/attachments`, {
        method: "POST",
        body: fd,
      });
    },
    getAttachmentNmr: (expId, attId) =>
      request(`/api/experiments/${encodeURIComponent(expId)}/attachments/${encodeURIComponent(attId)}/nmr`),
    openAttachmentLocal: (expId, attId) =>
      request(`/api/experiments/${encodeURIComponent(expId)}/attachments/${encodeURIComponent(attId)}/open-local`, {
        method: "POST",
      }),
    deleteAttachment: (expId, attId) =>
      request(`/api/experiments/${encodeURIComponent(expId)}/attachments/${encodeURIComponent(attId)}`, {
        method: "DELETE",
      }),
  };
})();
