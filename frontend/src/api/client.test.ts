import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiError, api, setStudentToken } from './client';

function mockFetch(status = 200, body: unknown = {}) {
  const fn = vi.fn(async () => new Response(JSON.stringify(body), { status }));
  vi.stubGlobal('fetch', fn);
  return fn;
}

const headersOf = (fn: ReturnType<typeof mockFetch>) =>
  ((fn.mock.calls[0] as unknown as [string, RequestInit])[1].headers ?? {}) as Record<string, string>;

describe('api client', () => {
  afterEach(() => {
    setStudentToken(null);
    vi.unstubAllGlobals();
  });

  it('sends the active profile token', async () => {
    const f = mockFetch(200, { cases: [] });
    setStudentToken('CR-AAAA-BBBB-CCCC-DDDD');
    await api.listCases(5);
    expect(headersOf(f)['X-Student-Token']).toBe('CR-AAAA-BBBB-CCCC-DDDD');
    expect(headersOf(f)['Content-Type']).toBe('application/json');
  });

  it('sends no token for open profiles', async () => {
    const f = mockFetch(200, { cases: [] });
    await api.listCases(1);
    expect(headersOf(f)['X-Student-Token']).toBeUndefined();
  });

  it('sends the teacher key only where asked, keeping JSON headers', async () => {
    const f = mockFetch(200, {});
    await api.getClassOverview(3, 'T-secret');
    expect(headersOf(f)['X-Teacher-Key']).toBe('T-secret');
    expect(headersOf(f)['Content-Type']).toBe('application/json');
  });

  it('raises ApiError with the status and server message', async () => {
    mockFetch(403, { detail: '该学习档案已加密保护' });
    const err = await api.getDashboard(9).catch((e) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(403);
    expect(err.message).toContain('加密保护');
  });

  it('trims recovery codes before sending', async () => {
    const f = mockFetch(200, { id: 1 });
    await api.loginWithRecoveryCode('  CR-AAAA-BBBB-CCCC-DDDD \n');
    const body = JSON.parse(String((f.mock.calls[0] as unknown as [string, RequestInit])[1].body));
    expect(body.access_token).toBe('CR-AAAA-BBBB-CCCC-DDDD');
  });
});
