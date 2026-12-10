// Supplied page logic: renders confirmed state only. Busy/error is UI state, separate from
// the game's playing/won/lost status. No automatic state-changing retries.
// P5 owned additions: completion message and disabled move controls after won/lost (applyControls),
// and restore of the last session after a browser refresh (only the session ID is kept in localStorage;
// the game state always comes from GET /api/sessions/{id}).
import { getBoard, createSession, loadSession, sendAction, requestHint } from './client.js';

const $ = (selector) => document.querySelector(selector);
const LAST_SESSION_KEY = 'treasure-hunt.lastSessionId';
let board = null;
let confirmed = null; // the last envelope the server confirmed
let busy = false;

function cellLabel(x, y, state) {
  if (board.walls.some((w) => w.x === x && w.y === y)) return 'wall';
  if (state && state.position.x === x && state.position.y === y) return 'you';
  const collected = state?.collected ?? [];
  if (board.treasures.some((t) => t.x === x && t.y === y && !collected.includes(t.id))) return 'T';
  if (board.exit.x === x && board.exit.y === y) return 'exit';
  return '';
}

/** True once the server has confirmed a won or lost game. */
function isFinished() {
  return confirmed !== null && confirmed.state.status !== 'playing';
}

/** Busy state and completion decide which controls are usable; nothing else re-enables a button. */
function applyControls() {
  $('#busy').hidden = !busy;
  const finished = isFinished();
  for (const button of document.querySelectorAll('button')) {
    const isMove = button.hasAttribute('data-direction');
    button.disabled = busy || (isMove && finished);
  }
}

function completionText(state) {
  if (state.status === 'won') {
    return `You won! You reached the exit with score ${state.score} and collected ${state.collected.length} treasure(s). Choose New game to play again.`;
  }
  return `Game over: you have no moves left (score ${state.score}). Choose New game to try again.`;
}

function render() {
  const grid = $('#board');
  grid.replaceChildren();
  const s = confirmed?.state;
  if (board) {
    for (let y = 0; y < board.height; y += 1) {
      for (let x = 0; x < board.width; x += 1) {
        const cell = document.createElement('div');
        const label = cellLabel(x, y, s);
        cell.className = 'cell' + (label === 'wall' ? ' wall' : '') + (label === 'you' ? ' player' : '');
        cell.dataset.x = String(x);
        cell.dataset.y = String(y);
        cell.textContent = label === 'wall' ? '' : label;
        grid.append(cell);
      }
    }
  }
  const show = (field, value) => { $(`[data-field="${field}"]`).textContent = value; };
  show('position', s ? `(${s.position.x},${s.position.y})` : '-');
  show('movesRemaining', s ? String(s.movesRemaining) : '-');
  show('score', s ? String(s.score) : '-');
  show('collected', s ? (s.collected.length ? s.collected.join(', ') : 'none') : '-');
  show('status', s ? s.status : '-');

  const completion = $('#completion');
  completion.hidden = !isFinished();
  completion.dataset.status = isFinished() ? s.status : '';
  completion.textContent = isFinished() ? completionText(s) : '';

  if (confirmed) $('#session-id').value = confirmed.sessionId;
  applyControls();
}

function setBusy(value) {
  busy = value;
  applyControls();
}

function showError(error) {
  const box = $('#error');
  if (!error) { box.hidden = true; box.textContent = ''; return; }
  box.hidden = false;
  box.textContent = `${error.code ?? 'ERROR'}: ${error.message}` + (error.requestId ? ` (request ${error.requestId})` : '');
}

/** The session ID is remembered in this browser only; the game state is never stored on the page. */
function rememberSession(sessionId) {
  try { localStorage.setItem(LAST_SESSION_KEY, sessionId); } catch { /* storage unavailable: restore is skipped */ }
}

function forgetSession() {
  try { localStorage.removeItem(LAST_SESSION_KEY); } catch { /* nothing to forget */ }
}

function rememberedSession() {
  try { return localStorage.getItem(LAST_SESSION_KEY); } catch { return null; }
}

/** Runs one request; confirmed state is assigned only after the awaited request succeeds. */
async function perform(work) {
  setBusy(true);
  showError(null);
  try {
    confirmed = await work();
    rememberSession(confirmed.sessionId);
  } catch (error) {
    showError(error); // recoverable: the previous confirmed state stays on screen
  } finally {
    setBusy(false);
    render();
  }
}

/** After a browser refresh: reload the remembered session from the server. A missing session is forgotten. */
async function restoreLastSession() {
  const saved = rememberedSession();
  if (!saved) return;
  setBusy(true);
  showError(null);
  try {
    confirmed = await loadSession(saved);
    rememberSession(confirmed.sessionId);
  } catch (error) {
    if (error.status === 404) {
      forgetSession();
      showError({ code: 'NOT_FOUND', message: 'Your last game could not be found. Choose New game to start again.' });
    } else {
      showError(error);
    }
  } finally {
    setBusy(false);
    render();
  }
}

$('#new-game').addEventListener('click', () => perform(() => createSession()));
$('#load-session').addEventListener('click', () => perform(() => loadSession($('#session-id').value.trim())));
for (const button of document.querySelectorAll('[data-direction]')) {
  button.addEventListener('click', () => {
    if (!confirmed) { showError({ code: 'NO_SESSION', message: 'Choose New game or Load session first.' }); return; }
    const fail = $('#fail-next').checked;
    $('#fail-next').checked = false; // the failure hook applies to one request only
    perform(() => sendAction(confirmed.sessionId, button.dataset.direction, fail));
  });
}

$('#hint').addEventListener('click', async () => {
  if (!confirmed) { showError({ code: 'NO_SESSION', message: 'Choose New game or Load session first.' }); return; }
  const box = $('#hint-result');
  setBusy(true);
  showError(null);
  try {
    const advice = await requestHint(confirmed.sessionId); // advice only: confirmed state is not replaced
    box.hidden = false;
    box.dataset.source = advice.source;
    box.textContent = advice.hint
      ? `Hint (${advice.source}): ${advice.hint.action.direction} - ${advice.hint.explanation}`
      : `Hint (${advice.source}): none - no permitted move`;
  } catch (error) {
    box.hidden = true;
    showError(error);
  } finally {
    setBusy(false);
  }
});

getBoard()
  .then((b) => { board = b; render(); return restoreLastSession(); })
  .catch(showError);
