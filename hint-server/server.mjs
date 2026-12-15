// Local hint server (the Week 3 hint handler, packaged for Week 5; changed for the Haunted Mansion).
//
//   POST /api/hint  { permittedDirections, position, target, stateVersion }
//     -> 200 { hint: { action: { type: "move", direction }, explanation } | null, source, requestId }
//   (the Week 3 W3.07 envelope: a Hint is an action plus an explanation)
//   GET  /healthz   ->  200 Healthy
//
// The .NET API is the only caller. It computes the legal moves with the C# rules and sends them as
// permittedDirections (N, E, S, W order). This service chooses ONLY among those directions. It holds no
// board, walls or movement rules (decision C). target is advice only: { x, y, label } or null.
// The "model" is a deterministic simulation selected with HINT_MODE; no live provider or key is used:
//   success     the simulated model suggests a permitted direction that moves towards the target (source "model")
//   validation  the simulated model answers with an impossible direction (fails validation -> fallback)
//   timeout     the simulated model answers after the deadline (-> fallback)
// Fallback: the first permitted direction in N, E, S, W order, or null. Advice never changes state.
import http from 'node:http';
import { pathToFileURL } from 'node:url';

const PORT = Number(process.env.HINT_PORT ?? 5056);
const MODE = process.env.HINT_MODE ?? 'success';
const DEADLINE_MS = Number(process.env.HINT_DEADLINE_MS ?? 400);
const ORDER = ['north', 'east', 'south', 'west'];
const STEP = Object.freeze({
  north: { dx: 0, dy: -1 },
  east: { dx: 1, dy: 0 },
  south: { dx: 0, dy: 1 },
  west: { dx: -1, dy: 0 },
});
const MAX_EXPLANATION = 160; // JavaScript string units, as in W3.07
const move = (direction) => ({ type: 'move', direction });

if (!['success', 'validation', 'timeout'].includes(MODE)) {
  console.error(`Unknown HINT_MODE '${MODE}'. Use success, validation or timeout.`);
  process.exit(2);
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const isCoordinate = (n) => Number.isInteger(n) && n >= 0 && n <= 1000;

/** Request shape only. Legality is never checked here: the C# server already decided it. */
export function parseRequest(body) {
  if (!body || typeof body !== 'object') return null;
  const { permittedDirections, position, target, stateVersion } = body;
  if (!Array.isArray(permittedDirections)) return null;
  if (!permittedDirections.every((d) => ORDER.includes(d))) return null;
  if (new Set(permittedDirections).size !== permittedDirections.length) return null;
  if (!position || !isCoordinate(position.x) || !isCoordinate(position.y)) return null;
  const hasTarget = target !== null && target !== undefined;
  if (hasTarget && (!isCoordinate(target.x) || !isCoordinate(target.y) || typeof target.label !== 'string')) return null;
  return {
    permitted: permittedDirections,
    position,
    target: hasTarget ? target : null,
    stateVersion: stateVersion ?? null,
  };
}

/** Simulated model. Deterministic per mode so classroom evidence is repeatable. */
async function simulatedModel(request) {
  if (MODE === 'timeout') {
    await sleep(DEADLINE_MS * 4);
    return { direction: request.permitted[0] ?? null, explanation: 'Late answer.' };
  }
  if (MODE === 'validation') {
    return { direction: 'up', explanation: 'Simulated invalid answer.' };
  }
  // success: head towards the target, otherwise the first permitted direction.
  const { position, target, permitted } = request;
  if (!target) return { direction: permitted[0] ?? null, explanation: 'Simulated model: no target left.' };
  const distance = (x, y) => Math.abs(target.x - x) + Math.abs(target.y - y);
  const here = distance(position.x, position.y);
  const closer = permitted.find((d) => distance(position.x + STEP[d].dx, position.y + STEP[d].dy) < here);
  const direction = closer ?? permitted[0] ?? null;
  return { direction, explanation: `Simulated model: ${direction} moves you closer to ${target.label}.` };
}

/** Runtime gate (W3.07): shape and permission only; explanation non-empty, at most 160 string units.
 * Usefulness is a separate human judgement. */
function validate(answer, permitted) {
  return answer !== null && typeof answer === 'object'
    && typeof answer.direction === 'string' && permitted.includes(answer.direction)
    && typeof answer.explanation === 'string' && answer.explanation.length > 0 && answer.explanation.length <= MAX_EXPLANATION;
}

export async function advise(request) {
  const answer = await Promise.race([simulatedModel(request), sleep(DEADLINE_MS).then(() => 'TIMEOUT')]);
  if (answer !== 'TIMEOUT' && validate(answer, request.permitted)) {
    return { hint: { action: move(answer.direction), explanation: answer.explanation }, source: 'model' };
  }
  const why = answer === 'TIMEOUT' ? 'simulated model timed out' : 'simulated model answer failed validation';
  const first = request.permitted[0] ?? null;
  // No permitted direction: hint is null (nothing to advise).
  return { hint: first ? { action: move(first), explanation: `Fallback (${why}): ${first} is the first permitted direction in N, E, S, W order.` } : null, source: 'fallback' };
}

function send(res, status, body, requestId) {
  res.writeHead(status, { 'Content-Type': 'application/json', 'X-Request-Id': requestId });
  res.end(JSON.stringify({ ...body, requestId }));
}

const server = http.createServer(async (req, res) => {
  const requestId = String(req.headers['x-request-id'] ?? `hint-${Date.now()}`);
  if (req.method === 'GET' && req.url === '/healthz') {
    res.writeHead(200, { 'Content-Type': 'text/plain' });
    res.end('Healthy');
    return;
  }
  if (req.method !== 'POST' || req.url !== '/api/hint') {
    send(res, 404, { code: 'NOT_FOUND', message: 'Unknown route' }, requestId);
    return;
  }
  let raw = '';
  for await (const chunk of req) raw += chunk;
  let body;
  try {
    body = JSON.parse(raw);
  } catch {
    send(res, 400, { code: 'INVALID_REQUEST', message: 'Body must be JSON.' }, requestId);
    return;
  }
  const request = parseRequest(body);
  if (!request) {
    send(res, 400, { code: 'INVALID_REQUEST', message: 'Expected { permittedDirections, position, target, stateVersion }.' }, requestId);
    return;
  }
  const result = await advise(request);
  // Bounded metadata only: no board, state or target contents in the log.
  console.log(JSON.stringify({ ts: new Date().toISOString(), requestId, mode: MODE, source: result.source,
    direction: result.hint?.action.direction ?? null, stateVersion: request.stateVersion }));
  send(res, 200, result, requestId);
});

// Start listening only when run directly (node server.mjs). Tests import the functions without a port.
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  server.listen(PORT, '127.0.0.1', () => console.log(`Hint server (simulated model mode: ${MODE}) on http://127.0.0.1:${PORT}`));
}
