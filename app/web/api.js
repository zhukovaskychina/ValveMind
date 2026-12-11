export function createApi(fetchImpl = (...args) => fetch(...args)) {
  async function request(url, options = {}) {
    const response = await fetchImpl(url, options);
    if (!response.ok) {
      let detail = response.statusText || 'request failed';
      try {
        const body = await response.json();
        detail = body.detail || detail;
      } catch {
        // keep status text
      }
      throw new Error(detail);
    }
    return response.json ? response.json() : response;
  }

  const authHeaders = (token) => (token ? { 'X-Admin-Token': token } : {});

  return {
    createJob(file, params) {
      const form = new FormData();
      form.append('file', file);
      form.append('params', JSON.stringify(params));
      return request('/api/jobs', { method: 'POST', body: form });
    },
    getJob(jobId) {
      return request(`/api/jobs/${jobId}`);
    },
    getResult(jobId) {
      return request(`/api/jobs/${jobId}/result`);
    },
    getEvents(jobId, after = 0) {
      return request(`/api/jobs/${jobId}/events?after=${after}`);
    },
    startRun(jobId, kind, params) {
      return request(`/api/jobs/${jobId}/runs`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ kind, params }),
      });
    },
    confirmProcess(jobId, payload) {
      return request(`/api/jobs/${jobId}/process/confirm`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
    },
    requestPlot(jobId, requestText) {
      return request(`/api/jobs/${jobId}/plots`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ request: requestText }),
      });
    },
    knowledgeAdminStatus(token = '') {
      return request('/api/knowledge/admin/status', {
        headers: authHeaders(token),
      });
    },
    listKnowledgeDocs(includeInternal = false, token = '') {
      return request(`/api/knowledge/docs?include_internal=${includeInternal ? 'true' : 'false'}`, {
        headers: authHeaders(token),
      });
    },
    getKnowledgeDoc(docId, token = '') {
      return request(`/api/knowledge/docs/${encodeURIComponent(docId)}`, {
        headers: authHeaders(token),
      });
    },
    searchKnowledge(query, { k = 6, filters = {}, publicOnly = true, token = '' } = {}) {
      return request('/api/knowledge/search', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...authHeaders(token) },
        body: JSON.stringify({ query, k, filters, public_only: publicOnly }),
      });
    },
    answerKnowledge(query, { k = 6, filters = {}, publicOnly = true, token = '' } = {}) {
      return request('/api/knowledge/answer', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...authHeaders(token) },
        body: JSON.stringify({ query, k, filters, public_only: publicOnly }),
      });
    },
    ingestKnowledge(file, meta, token = '') {
      const form = new FormData();
      form.append('file', file);
      form.append('meta', JSON.stringify(meta));
      return request('/api/knowledge/ingest', {
        method: 'POST',
        headers: authHeaders(token),
        body: form,
      });
    },
    deleteKnowledgeDoc(docId, token = '') {
      return request(`/api/knowledge/docs/${encodeURIComponent(docId)}`, {
        method: 'DELETE',
        headers: authHeaders(token),
      });
    },
    health() {
      return request('/api/health');
    },
  };
}

if (typeof window !== 'undefined') {
  window.VM_API = createApi();
}
