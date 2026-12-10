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
