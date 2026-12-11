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

test('routeMessage posts the message and compact report', async () => {
  const calls = [];
  const api = createApi(async (url, opts) => {
    calls.push([url, opts.method, opts.body]);
    return { ok: true, json: async () => ({ kind: 'start_cfd', params: {} }) };
  });
  const out = await api.routeMessage('跑一版', { status: 'done', cfd: {} });
  assert.equal(out.kind, 'start_cfd');
  assert.equal(calls[0][0], '/api/route');
  assert.equal(calls[0][1], 'POST');
  assert.deepEqual(JSON.parse(calls[0][2]), {
    message: '跑一版',
    report: { status: 'done', cfd: {} },
  });
});

test('conversation api creates and appends messages', async () => {
  const calls = [];
  const api = createApi(async (url, opts) => {
    calls.push([url, opts.method, opts.body]);
    return { ok: true, json: async () => ({ id: 'c1', message_count: 1 }) };
  });
  await api.listConversations();
  await api.createConversation('新对话');
  await api.getConversation('c1');
  await api.appendConversationMessage('c1', 'user', '你好', { at: 1 });
  assert.equal(calls[0][0], '/api/conversations');
  assert.equal(calls[1][1], 'POST');
  assert.deepEqual(JSON.parse(calls[1][2]), { title: '新对话' });
  assert.equal(calls[2][0], '/api/conversations/c1');
  assert.equal(calls[3][0], '/api/conversations/c1/messages');
  assert.deepEqual(JSON.parse(calls[3][2]), {
    role: 'user',
    text: '你好',
    meta: { at: 1 },
  });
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
