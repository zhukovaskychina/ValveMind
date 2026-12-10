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
    health() {
      return request('/api/health');
    },
  };
}

if (typeof window !== 'undefined') {
  window.VM_API = createApi();
}
