// Haunted Mansion page. The server is the only source of game rules and game state.
// This file draws the state the server confirmed, and describes what changed after each move.
// It never decides whether a move is legal. Rejected moves leave the confirmed state untouched.
import { request } from './mansion-client.js';

const BOARD_ID = 'mansion-5x5';
const LAST_SESSION_KEY = 'haunted-mansion.lastSessionId'; 

const $ = (selector) => document.querySelector(selector);

const ERROR_TEXT = {
  ILLEGAL_ACTION: 'A wall or the edge of the mansion blocks that way. No move used.',
  DOOR_LOCKED: 'The door is locked. Find the key first. No move used.',
  EXIT_LOCKED: 'The exit stays locked until you hold all three clues and the key. No move used.',
  GAME_COMPLETE: 'This game is over. Choose New game to play again.',
  SAVE_FAILED: 'The move could not be saved. The last saved position is still shown.',
  NOT_FOUND: 'That game could not be found.',
  INVALID_REQUEST: 'The server did not accept that request.',
  NO_SESSION: 'Choose New game or Load first.',
  HINT_UNAVAILABLE: 'The hint service is unavailable. The game is unchanged.',
};

let board = null;      // board of the current game: the board document the server sent with the session
let confirmed = null;  // last envelope the server confirmed
let busy = false;

const DIRECTION_NAME = { north: 'north', south: 'south', east: 'east', west: 'west' };

/** True once the server has confirmed a won or lost game. */
function isFinished() {
  return confirmed !== null && confirmed.state.status !== 'playing';
}

/** Busy state, board loading and completion decide which controls can be used. */
function applyControls() {
  $('#busy').hidden = !busy;
  const ready = board !== null;
  const finished = isFinished();
  const hasSession = confirmed !== null;
  for (const button of document.querySelectorAll('button')) {
    const isMove = button.hasAttribute('data-direction');
    if (isMove) {
      button.disabled = busy || !ready || !hasSession || finished;
    } else if (button.id === 'hint') {
      // Hints are advice for an unfinished game only. The server also returns no hint once the game is over.
      button.disabled = busy || !ready || !hasSession || finished;
    } else {
      button.disabled = busy || !ready;
    }
  }
}

function clearHint() {
  const box = $('#hint-result');
  box.hidden = true;
  box.replaceChildren();
  delete box.dataset.source;
}

/** Shows the server's advice as text. The page never checks whether the direction is legal. */
function showHint(advice) {
  const box = $('#hint-result');
  box.hidden = false;
  box.dataset.source = advice.source;
  box.replaceChildren();
  if (!advice.hint) {
    box.append(`No hint: there is no permitted move from here (${advice.source}).`);
    return;
  }
  const direction = document.createElement('strong');
  direction.className = 'hint-direction';
  direction.textContent = `Try ${advice.hint.action.direction}`;
  const note = document.createElement('span');
  note.textContent = ` ${advice.hint.explanation}`;
  box.append(direction, note);
}

/** Asks the server for advice. Advice never changes the game, so the confirmed state is not replaced. */
async function askHint() {
  if (!confirmed) { showError({ code: 'NO_SESSION' }); return; }
  setBusy(true);
  showError(null);
  clearHint();
  try {
    showHint(await request(`/api/sessions/${encodeURIComponent(confirmed.sessionId)}/hint`, {}));
  } catch (error) {
    showError(error);
  } finally {
    setBusy(false);
  }
}

function setBusy(value) {
  busy = value;
  applyControls();
}

function showError(error) {
  const box = $('#error');
  if (!error) { box.hidden = true; box.textContent = ''; return; }
  const text = ERROR_TEXT[error.code] ?? error.message ?? 'Something went wrong.';
  box.hidden = false;
  box.textContent = `${text}` + (error.code ? ` (${error.code})` : '') + (error.requestId ? ` Request ${error.requestId}.` : '');
}

function setMessage(text) {
  $('#message').textContent = text;
}

/** Only the session ID is remembered in this browser. The game state always comes from the server. */
function rememberSession(sessionId) {
  try { localStorage.setItem(LAST_SESSION_KEY, sessionId); } catch { /* storage unavailable: restore is skipped */ }
}

function forgetSession() {
  try { localStorage.removeItem(LAST_SESSION_KEY); } catch { /* nothing to forget */ }
}

function rememberedSession() {
  try { return localStorage.getItem(LAST_SESSION_KEY); } catch { return null; }
}

/** Describes a tile for screen readers and selects its sprite. Pure display logic, no rules. */
function describeTile(x, y, s) {
  const at = (p) => p.x === x && p.y === y;
  if (board.walls.some(at)) return { kind: 'wall', label: 'Wall' };
  const tile = { kinds: ['floor'], sprite: null, label: 'Floor', taken: false, encountered: false };

  if (at(board.start)) { tile.kinds.push('start'); tile.label = 'Start'; }

  const clue = board.clues.find(at);
  if (clue) {
    const index = board.clues.indexOf(clue) + 1;
    const found = s?.collected.includes(clue.id) ?? false;
    tile.sprite = 's-clue';
    tile.taken = found;
    tile.label = `Clue ${index}${found ? ' (found)' : ' (not found yet)'}`;
  }

  if (board.key && at(board.key)) {
    const found = s?.collected.includes(board.key.id) ?? false;
    tile.sprite = 's-key';
    tile.taken = found;
    tile.label = `Key${found ? ' (collected)' : ' (not collected yet)'}`;
  }

  const door = board.doors.find(at);
  if (door) {
    const open = s?.doorOpen ?? false;
    tile.sprite = open ? 's-door-open' : 's-door-locked';
    tile.label = open ? 'Mansion door (open)' : 'Mansion door (locked)';
  }

  if (at(board.exit)) {
    tile.sprite = 's-exit';
    tile.label = 'Exit';
  }

  const ghost = board.ghosts.find(at);
  if (ghost) {
    const letter = ghost.id.endsWith('a') ? 'A' : 'B';
    const met = s?.ghostsEncountered.includes(ghost.id) ?? false;
    tile.sprite = 's-ghost';
    tile.encountered = met;
    tile.label = `Ghost ${letter}${met ? ' (already met)' : ''}: costs 2 moves and 5 score on first entry`;
  }

  if (s && at(s.position)) {
    tile.player = true;
    tile.label = `Detective, you are here. ${tile.label}`;
  }
  return tile;
}

function svgUse(id, extraClass) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('viewBox', '0 0 16 16');
  svg.setAttribute('aria-hidden', 'true');
  svg.setAttribute('focusable', 'false');
  svg.setAttribute('class', `sprite ${extraClass}`.trim());
  const use = document.createElementNS('http://www.w3.org/2000/svg', 'use');
  use.setAttribute('href', `#${id}`);
  svg.append(use);
  return svg;
}

function renderBoard(s) {
  const grid = $('#board');
  grid.replaceChildren();
  if (!board) return;
  grid.style.gridTemplateColumns = `repeat(${board.width}, minmax(0, 1fr))`;
  grid.style.gridTemplateRows = `repeat(${board.height}, minmax(0, 1fr))`;
  for (let y = 0; y < board.height; y += 1) {
    for (let x = 0; x < board.width; x += 1) {
      const tile = describeTile(x, y, s);
      const cell = document.createElement('div');
      cell.className = 'tile ' + (tile.kind === 'wall' ? 'wall' : 'floor') + (tile.kinds?.includes('start') ? ' start' : '');
      if (tile.taken) cell.classList.add('taken');
      if (tile.encountered) cell.classList.add('met');
      cell.setAttribute('role', 'img');
      cell.setAttribute('aria-label', `${tile.label} at column ${x + 1}, row ${y + 1}`);
      cell.dataset.x = String(x);
      cell.dataset.y = String(y);
      if (tile.sprite) cell.append(svgUse(tile.sprite, tile.sprite === 's-ghost' ? 'ghost' : ''));
      if (tile.player) cell.append(svgUse('s-detective', 'player'));
      grid.append(cell);
    }
  }
}

function renderStats(s) {
  const show = (field, value) => { $(`[data-field="${field}"]`).textContent = value; };
  if (!s) {
    for (const field of ['position', 'movesRemaining', 'score', 'clues', 'key', 'door', 'ghosts']) show(field, '-');
    return;
  }
  const clues = s.collected.filter((id) => id.startsWith('clue-')).length;
  show('position', `(${s.position.x},${s.position.y})`);
  show('movesRemaining', String(s.movesRemaining));
  show('score', String(s.score));
  show('clues', `${clues} of ${board.clues.length}`);
  show('key', s.hasKey ? 'Held' : 'Not found');
  show('door', s.doorOpen ? 'Open' : 'Locked');
  show('ghosts', `${s.ghostsEncountered.length} of ${board.ghosts.length}`);
}

function renderOutcome(s) {
  const box = $('#outcome');
  box.hidden = !isFinished();
  box.dataset.status = isFinished() ? s.status : '';
  if (!isFinished()) { box.textContent = ''; return; }
  box.textContent = s.status === 'won'
    ? `You escaped the mansion! Final score ${s.score}, with ${s.movesRemaining} moves to spare. Choose New game to play again.`
    : `Case failed: you ran out of moves (score ${s.score}). Choose New game to try again.`;
}

function render() {
  // Each game has its own arrangement. The board always comes from the session the server confirmed.
  if (confirmed?.board) board = confirmed.board;
  const s = confirmed?.state ?? null;
  renderBoard(s);
  renderStats(s);
  renderOutcome(s);
  if (confirmed) $('#session-id').value = confirmed.sessionId;
  applyControls();
}

/** Describes what changed between two confirmed states. Only reads the server's answer. */
function describeChange(before, after, direction) {
  if (after.status === 'won') return 'You reached the exit with all three clues and the key.';
  if (after.status === 'lost') return 'Out of moves.';
  const parts = [`Moved ${DIRECTION_NAME[direction]}.`];
  const newIds = after.collected.filter((id) => !before.collected.includes(id));
  for (const id of newIds) {
    if (id.startsWith('clue-')) parts.push(`Clue found (+${board.clues.find((c) => c.id === id)?.value ?? 10} score).`);
    if (id === 'key') parts.push(`Key collected (+${board.key.value} score).`);
  }
  if (!before.doorOpen && after.doorOpen) parts.push('The locked door opens.');
  if (after.ghostsEncountered.length > before.ghostsEncountered.length) {
    parts.push('A ghost! 2 moves and 5 score lost.');
  }
  return parts.join(' ');
}

/** Runs one server request. Confirmed state changes only after the awaited request succeeds. */
async function perform(work, describe) {
  setBusy(true);
  showError(null);
  clearHint(); // advice about the previous position no longer applies
  const before = confirmed;
  try {
    confirmed = await work();
    rememberSession(confirmed.sessionId);
    setMessage(describe && before ? describeChange(before.state, confirmed.state, describe) : '');
  } catch (error) {
    showError(error); // rejected or failed: the previous confirmed state stays on screen
    setMessage('');
  } finally {
    setBusy(false);
    render();
  }
}

/** Starts a new generated game. The server never repeats the layout of the game it is replacing. */
function createGame() {
  const previousSessionId = confirmed?.boardId === BOARD_ID ? confirmed.sessionId : undefined;
  return perform(async () => {
    const env = await request('/api/sessions', { boardId: BOARD_ID, previousSessionId });
    return env;
  }, null);
}

/** Loads a session by ID and makes sure it is a mansion game. */
async function loadGame(sessionId) {
  const env = await request(`/api/sessions/${encodeURIComponent(sessionId)}`);
  if (env.boardId !== BOARD_ID) {
    const error = new Error('That game is not a Haunted Mansion game.');
    error.code = 'NOT_MANSION_GAME';
    throw error;
  }
  return env;
}

/** After a browser refresh: reload the remembered mansion session from the server. */
async function restoreLastSession() {
  const saved = rememberedSession();
  if (!saved) return;
  setBusy(true);
  showError(null);
  try {
    confirmed = await loadGame(saved);
    rememberSession(confirmed.sessionId);
  } catch (error) {
    if (error.status === 404 || error.code === 'NOT_MANSION_GAME') {
      forgetSession();
      showError({ code: error.code === 'NOT_MANSION_GAME' ? 'NOT_MANSION_GAME' : 'NOT_FOUND', message: error.message });
    } else {
      showError(error);
    }
  } finally {
    setBusy(false);
    render();
  }
}

$('#new-game').addEventListener('click', () => createGame());
$('#hint').addEventListener('click', () => askHint());

$('#load-session').addEventListener('click', () => {
  const id = $('#session-id').value.trim();
  if (!id) { showError({ code: 'NO_SESSION', message: 'Paste a session ID first.' }); return; }
  perform(() => loadGame(id), null);
});

for (const button of document.querySelectorAll('[data-direction]')) {
  button.addEventListener('click', () => {
    if (!confirmed) { showError({ code: 'NO_SESSION' }); return; }
    const fail = $('#fail-next').checked;
    $('#fail-next').checked = false; // the failure hook applies to one request only
    const direction = button.dataset.direction;
    perform(() => request(`/api/sessions/${confirmed.sessionId}/actions`, { type: 'move', direction }, fail), direction);
  });
}

// Until a game is confirmed, the page shows the approved reference board from GET /api/boards/{id}. A new game
// (or a loaded game) replaces it with that game's own board from the server.
request(`/api/boards/${BOARD_ID}`)
  .then((b) => {
    board = b;
    $('#loading').hidden = true;
    render();
    return restoreLastSession();
  })
  .catch((error) => {
    $('#loading').hidden = true;
    showError(error);
    applyControls();
  });
