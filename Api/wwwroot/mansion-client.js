// HTTP client for the Haunted Mansion page. All paths are relative and same-origin.

/**
 * Sends fetch, awaits the response, reads JSON and throws on a non-success status.
 * A fulfilled fetch promise is not HTTP success: a 409 still resolves fetch.
 */
export async function request(path, body, fail = false) {
  const headers = { Accept: 'application/json' };
  const init = { method: body === undefined ? 'GET' : 'POST', headers };
  if (body !== undefined) {
    headers['Content-Type'] = 'application/json';
    init.body = JSON.stringify(body);
  }
  if (fail) headers['X-Training-Failure'] = 'after-write';

  const response = await fetch(path, init);
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const error = new Error(data?.message ?? `HTTP ${response.status}`);
    error.status = response.status;
    error.code = data?.code ?? 'HTTP_ERROR';
    error.requestId = data?.requestId ?? response.headers.get('X-Request-Id');
    throw error;
  }
  return data;
}
