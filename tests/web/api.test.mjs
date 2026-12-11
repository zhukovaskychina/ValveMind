import test from 'node:test';
import assert from 'node:assert/strict';
import { createApi } from '../../app/web/api.js';

test('startRun posts to /runs', async () => {
  const calls = [];
  const api = createApi(async (url, opts) => {
    calls.push([url, opts.method, opts.body]);
    return { ok: true, json: async () => ({ run_id: 'r1' }) };
  });
  const out = await api.startRun('j1', 'cfd', { opening: 100 });
  assert.equal(out.run_id, 'r1');
  assert.equal(calls[0][0], '/api/jobs/j1/runs');
  assert.equal(calls[0][1], 'POST');
});

test('case api uses public listing and card search', async () => {
  const calls = [];
  const api = createApi(async (url, opts) => {
    calls.push([url, opts.method, opts.body]);
    return { ok: true, json: async () => ({ cases: [] }) };
  });
  await api.listCases(true);
  await api.searchCases({ caseCard: { dn: 150 } });
  assert.equal(calls[0][0], '/api/cases?public_only=true');
  assert.equal(calls[1][0], '/api/cases/search');
  assert.deepEqual(JSON.parse(calls[1][2]), { case: { dn: 150 }, k: 10 });
});
