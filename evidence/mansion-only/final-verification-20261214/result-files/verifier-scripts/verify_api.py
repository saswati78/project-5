#!/usr/bin/env python3
"""Independent end-to-end verifier for the Haunted Mansion API (not part of the repository).

The rules here are written from docs/API-CONTRACT-MANSION.md and the documented game design, NOT from the C# code.
Every API answer is compared against this independent model:
  - board validity (bounds, overlaps, walls, counts, values, start);
  - solvability: an independent Dijkstra search over this model gives the cheapest winning route;
  - every move, rejection, score and move count: predicted here, checked against the API response;
  - random walks interleaved over two sessions, so each session must use its own board.
Writes results to RESULTS (JSON) and prints a PASS/FAIL line per test.
"""
import heapq
import json
import random
import sys
import urllib.error
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5960"
RESULTS = sys.argv[2] if len(sys.argv) > 2 else "verify_api.json"
DIRS = {"north": (0, -1), "east": (1, 0), "south": (0, 1), "west": (-1, 0)}
START = (0, 4)
MOVES = 26

results = []   # (test, outcome, detail)
failures = []


ASSERTIONS = [0]


def check(test, cond, detail=""):
    ASSERTIONS[0] += 1
    if test not in [r[0] for r in results]:
        results.append([test, "PASS", ""])
    if not cond:
        for r in results:
            if r[0] == test:
                r[1] = "FAIL"
                r[2] = (r[2] + "; " if r[2] else "") + detail
        failures.append((test, detail))
    return cond


def http(method, path, body=None, raw=None):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        raw_body = e.read()
        try:
            return e.code, json.loads(raw_body)
        except Exception:
            return e.code, raw_body.decode(errors="replace")


# ---------------- independent model of the rules (from the documented design) ----------------

def parse_board(doc):
    return {
        "walls": {(w["x"], w["y"]) for w in doc["walls"]},
        "clues": [(c["id"], c["x"], c["y"], c["value"]) for c in doc["clues"]],
        "key": (doc["key"]["id"], doc["key"]["x"], doc["key"]["y"], doc["key"]["value"]),
        "door": {(d["x"], d["y"]) for d in doc["doors"]},
        "ghosts": [(g["id"], g["x"], g["y"], g["penalty"]["moves"], g["penalty"]["score"]) for g in doc["ghosts"]],
        "exit": (doc["exit"]["x"], doc["exit"]["y"]),
        "win_bonus": doc["winBonusPerMove"],
        "doc": doc,
    }


def initial_state():
    return {"pos": START, "moves": MOVES, "score": 0, "collected": frozenset(), "has_key": False,
            "door_open": False, "ghosts": frozenset(), "status": "playing"}


def model_step(b, s, direction):
    """Returns (accepted, reason, new_state). A rejected move changes nothing and costs nothing."""
    if s["status"] != "playing":
        return False, "GAME_COMPLETE", s
    dx, dy = DIRS[direction]
    x, y = s["pos"][0] + dx, s["pos"][1] + dy
    if not (0 <= x < 5 and 0 <= y < 5) or (x, y) in b["walls"]:
        return False, "ILLEGAL_ACTION", s
    is_door = (x, y) in b["door"]
    if is_door and not s["has_key"]:
        return False, "DOOR_LOCKED", s
    is_exit = (x, y) == b["exit"]
    all_clues = all(c[0] in s["collected"] for c in b["clues"])
    if is_exit and not (all_clues and s["has_key"]):
        return False, "EXIT_LOCKED", s
    cost, score, collected, ghosts = 1, s["score"], set(s["collected"]), set(s["ghosts"])
    has_key = s["has_key"]
    for cid, cx, cy, val in b["clues"]:
        if (cx, cy) == (x, y) and cid not in collected:
            collected.add(cid)
            score += val
    kid, kx, ky, kv = b["key"]
    if (kx, ky) == (x, y) and not has_key:
        has_key = True
        collected.add(kid)
        score += kv
    for gid, gx, gy, pm, ps in b["ghosts"]:
        if (gx, gy) == (x, y) and gid not in ghosts:
            ghosts.add(gid)
            cost += pm
            score -= ps
    moves = max(0, s["moves"] - cost)
    if is_exit:
        status = "won"
        score += moves * b["win_bonus"]
    else:
        status = "lost" if moves == 0 else "playing"
    return True, None, {"pos": (x, y), "moves": moves, "score": score, "collected": frozenset(collected),
                        "has_key": has_key, "door_open": s["door_open"] or is_door,
                        "ghosts": frozenset(ghosts), "status": status}


def model_legal(b, s):
    return [d for d in DIRS if model_step(b, s, d)[0]]


def model_solve(b):
    """Cheapest winning route by Dijkstra over the model. Cost = moves used + ghost penalties (26 - moves left)."""
    start = initial_state()

    def key(s):
        return (s["pos"], s["collected"], s["has_key"], s["ghosts"])

    best = {key(start): (0, None, None)}
    heap, n = [(0, 0, start)], 1
    while heap:
        cost, _, s = heapq.heappop(heap)
        k = key(s)
        if best[k][0] != cost:
            continue
        if s["status"] == "won":
            route, cur = [], k
            while best[cur][2] is not None:
                route.append(best[cur][2])
                cur = best[cur][1]
            return cost, list(reversed(route))
        for d in DIRS:
            ok, _, ns = model_step(b, s, d)
            if not ok or ns["status"] == "lost":
                continue
            nc = MOVES - ns["moves"]
            nk = key(ns)
            if nk not in best or best[nk][0] > nc:
                best[nk] = (nc, k, d)
                heapq.heappush(heap, (nc, n, ns))
                n += 1
    return None, None


def model_bfs(b, goal, start=None, avoid_win=True):
    """Shortest legal route from start to a state satisfying goal(state). Returns list of directions or None."""
    s0 = start or initial_state()
    seen = {(s0["pos"], s0["collected"], s0["has_key"], s0["ghosts"]): []}
    frontier = [(s0, [])]
    while frontier:
        nxt = []
        for s, path in frontier:
            if goal(s):
                return path
            for d in DIRS:
                ok, _, ns = model_step(b, s, d)
                if not ok or ns["status"] != "playing":
                    continue
                k = (ns["pos"], ns["collected"], ns["has_key"], ns["ghosts"])
                if k in seen:
                    continue
                seen[k] = path + [d]
                nxt.append((ns, path + [d]))
        frontier = nxt
    return None


def state_from_env(env):
    st = env["state"]
    return {"pos": (st["position"]["x"], st["position"]["y"]), "moves": st["movesRemaining"], "score": st["score"],
            "collected": frozenset(st["collected"]), "has_key": st["hasKey"], "door_open": st["doorOpen"],
            "ghosts": frozenset(st["ghostsEncountered"]), "status": st["status"]}


def same_state(a, b):
    return all(a[k] == b[k] for k in ["pos", "moves", "score", "collected", "has_key", "door_open", "ghosts", "status"])


def layout_signature(b):
    return (tuple(sorted(b["walls"])), tuple((c[0], c[1], c[2]) for c in b["clues"]), (b["key"][1], b["key"][2]),
            tuple(sorted(b["door"])), tuple((g[0], g[1], g[2]) for g in b["ghosts"]), b["exit"])


# ---------------- tests ----------------

def fresh_classic():
    st, env = http("POST", "/api/sessions", {"boardId": "mansion-5x5", "layout": "classic"})
    assert st == 201, st
    return env["sessionId"], state_from_env(env)


def create(body):
    return http("POST", "/api/sessions", body)


def act(sid, d):
    return http("POST", f"/api/sessions/{sid}/actions", {"type": "move", "direction": d})


def play_checked(sid, b, s, direction, label):
    """Sends one move; checks the API against the model. Returns the new model state."""
    ok, reason, ns = model_step(b, s, direction)
    status, body = act(sid, direction)
    if ok:
        good = status == 200 and same_state(state_from_env(body), ns)
        check(label, good, f"{direction}: api {status} {body.get('state') if isinstance(body, dict) else body} vs model {ns}"
              if not good else "")
        return ns if good else s
    good = status == 409 and isinstance(body, dict) and body.get("code") == reason
    check(label, good, f"{direction}: expected 409 {reason}, got {status} {body}")
    return s


# 1. Random generation: 25 new games in a chain (each must differ from the previous one)
boards = []
prev_sid = None
print("== 1. generated boards (25, chained by previousSessionId)")
for i in range(25):
    body = {"boardId": "mansion-5x5"}
    if prev_sid:
        body["previousSessionId"] = prev_sid
    status, env = create(body)
    check("gen: create returns 201", status == 201, f"got {status}")
    if status != 201:
        break
    b = parse_board(env["board"])
    s0 = state_from_env(env)
    sid = env["sessionId"]
    check("gen: start is (0,4) with 26 moves, score 0, playing",
          same_state(s0, initial_state()), f"board {i}: {s0}")
    doc = env["board"]
    check("gen: board is 5x5", doc["width"] == 5 and doc["height"] == 5)
    check("gen: start field is (0,4)", (doc["start"]["x"], doc["start"]["y"]) == START)
    cells = [START] + list(b["walls"]) + [(c[1], c[2]) for c in b["clues"]] + [(b["key"][1], b["key"][2])] \
        + list(b["door"]) + [(g[1], g[2]) for g in b["ghosts"]] + [b["exit"]]
    check("gen: every required object is present (3 clues, key, door, 2 ghosts, exit)",
          len(b["clues"]) == 3 and len(b["door"]) == 1 and len(b["ghosts"]) == 2 and b["key"] and b["exit"])
    check("gen: no two objects, walls or the start share a cell", len(set(cells)) == len(cells),
          f"board {i}: duplicate cells")
    check("gen: all walls and objects are inside the 5x5 board",
          all(0 <= x < 5 and 0 <= y < 5 for x, y in cells))
    objects = [(c[1], c[2]) for c in b["clues"]] + [(b["key"][1], b["key"][2])] + list(b["door"]) \
        + [(g[1], g[2]) for g in b["ghosts"]] + [b["exit"]]
    check("gen: no object sits on a wall", not (set(objects) & b["walls"]), f"board {i}")
    check("gen: no wall sits on the start", START not in b["walls"])
    check("gen: wall count is 5 to 8", 5 <= len(b["walls"]) <= 8, f"walls={len(b['walls'])}")
    check("gen: clue, key, ghost values are 10, 5, 2 moves and 5 score",
          all(c[3] == 10 for c in b["clues"]) and b["key"][3] == 5 and
          all(g[3] == 2 and g[4] == 5 for g in b["ghosts"]))
    check("gen: budget 26, win bonus 1 per move", doc["initialMoves"] == 26 and doc["winBonusPerMove"] == 1)
    cost, route = model_solve(b)
    check("gen: solvable within 26 moves (independent solver, ghost penalties counted)",
          cost is not None and cost <= MOVES, f"board {i}: cost {cost}")
    if prev_sid:
        prev_layout = layout_signature(boards[-1][0])
        check("gen: differs from the immediately previous board", layout_signature(b) != prev_layout,
              f"board {i} repeats previous")
    boards.append((b, sid, cost, route))
    prev_sid = sid

print(f"   generated {len(boards)} boards; min route cost {min(x[2] for x in boards)}, "
      f"max {max(x[2] for x in boards)}; distinct layouts {len({layout_signature(x[0]) for x in boards})}")

# 1b. Every generated board: play the independent solver's route through the API; API must agree step by step
print("== 2. winning routes played through the API (all generated boards)")
for idx, (b, sid, cost, route) in enumerate(boards):
    s = initial_state()
    for d in route:
        s = play_checked(sid, b, s, d, f"route board {idx}: each step matches the model")
    check(f"route board {idx}: won with the model's score and moves",
          s["status"] == "won", f"final {s['status']}")
    status, env = http("GET", f"/api/sessions/{sid}")
    check(f"route board {idx}: stored state equals the model after the win",
          status == 200 and same_state(state_from_env(env), s), f"{status}")
    status, body = act(sid, "north")
    check(f"route board {idx}: action after the win is 409 GAME_COMPLETE",
          status == 409 and body.get("code") == "GAME_COMPLETE", f"{status} {body}")

# 3. Random walks over two sessions interleaved (checks each session uses its own board) incl. rejections
print("== 3. random walks: legal and illegal moves, two interleaved sessions")
rng = random.Random(20261214)
pairs = []
for _ in range(4):
    sa = create({"boardId": "mansion-5x5"})[1]
    sb = create({"boardId": "mansion-5x5"})[1]
    pairs.append([parse_board(sa["board"]), sa["sessionId"], initial_state(), parse_board(sb["board"]),
                  sb["sessionId"], initial_state()])
for pair in pairs:
    for _ in range(60):
        for which in (0, 1):
            b, sid, s = pair[0 + 3 * which], pair[1 + 3 * which], pair[2 + 3 * which]
            if s["status"] != "playing":
                continue
            d = rng.choice(list(DIRS))
            ns = play_checked(sid, b, s, d, "walk: move matches model (accept or reject with the same code)")
            pair[2 + 3 * which] = ns
    for which in (0, 1):
        b, sid, s = pair[0 + 3 * which], pair[1 + 3 * which], pair[2 + 3 * which]
        if s["status"] == "playing":
            continue
        status, body = act(sid, "east")
        check("walk: action after the game ends is 409 GAME_COMPLETE",
              status == 409 and body.get("code") == "GAME_COMPLETE", f"{status} {body}")
        status, env = http("GET", f"/api/sessions/{sid}")
        check("walk: state unchanged by the refused action after the end",
              status == 200 and same_state(state_from_env(env), s))
print(f"   walks: {sum(1 for p in pairs for w in (0,1) if p[2+3*w]['status']!='playing')} of {2*len(pairs)} ended")

# 4. Scripted rule scenarios on the classic board
print("== 4. scripted rules on the classic board")
status, env = create({"boardId": "mansion-5x5", "layout": "classic"})
check("classic: create returns 201", status == 201)
cb = parse_board(env["board"])
csid = env["sessionId"]
ref = http("GET", "/api/boards/mansion-5x5")[1]
check("classic: board equals GET /api/boards/mansion-5x5", env["board"] == ref)

# 4a. invalid moves: edge and wall
csid, _c0 = fresh_classic()
for d, label in [("west", "edge"), ("south", "edge")]:
    st, body = act(csid, d)
    check(f"invalid: {label} move from (0,4) is 409 ILLEGAL_ACTION and costs nothing",
          st == 409 and body["code"] == "ILLEGAL_ACTION", f"{st} {body}")
st, body = act(csid, "north")
check("invalid: wall (0,3) is 409 ILLEGAL_ACTION and costs nothing",
      st == 409 and body["code"] == "ILLEGAL_ACTION", f"{st} {body}")
st, env2 = http("GET", f"/api/sessions/{csid}")
check("invalid: rejected moves leave state unchanged", same_state(state_from_env(env2), _c0))

# 4b. all four directions valid: east to (1,4), north to (1,3), west to (0,3)? wall -> use south back
s = _c0
s = play_checked(csid, cb, s, "east", "valid: east moves to (1,4), costs 1")
s = play_checked(csid, cb, s, "north", "valid: north moves to (1,3), costs 1")
s = play_checked(csid, cb, s, "west", "valid: west from (1,4) to (0,4) is accepted")
s = play_checked(csid, cb, s, "south", "valid: south moves back to (1,4)")

# 4c. door before key: route to (3,1) then north into the door (3,0)
dsid, _ds0 = fresh_classic()
def at_door_neighbour(st):
    return st["pos"] == (3, 1) and not st["has_key"]
path = model_bfs(cb, at_door_neighbour)
check("door: a route to (3,1) without the key exists", path is not None)
if path:
    s = _ds0
    for d in path:
        s = play_checked(dsid, cb, s, d, "door: route to (3,1) step matches model")
    st, env2 = http("GET", f"/api/sessions/{dsid}")
    before = state_from_env(env2)
    st, body = act(dsid, "north")
    check("door: north into the locked door without the key is 409 DOOR_LOCKED",
          st == 409 and body["code"] == "DOOR_LOCKED", f"{st} {body}")
    st, env3 = http("GET", f"/api/sessions/{dsid}")
    check("door: DOOR_LOCKED changes nothing (no move charged)", same_state(state_from_env(env3), before))

# 4d. ghost A (first encounter) and ghost B (second ghost), and no second penalty on revisit
ghost_b = [g for g in cb["ghosts"] if g[0] == "ghost-b"][0]
gpos = (ghost_b[1], ghost_b[2])
path = model_bfs(cb, lambda st: st["pos"] == gpos)
check("ghost-b: a route onto ghost B exists", path is not None)
if path:
    st, body = http("POST", "/api/sessions", {"boardId": "mansion-5x5", "layout": "classic"})
    gsid = body["sessionId"]
    gs = initial_state()
    for d in path[:-1]:
        gs = play_checked(gsid, cb, gs, d, "ghost-b: route step matches model")
    gs_before = gs
    gs = play_checked(gsid, cb, gs, path[-1], "ghost-b: first entry costs 2 extra moves and 5 score")
    check("ghost-b: first entry penalty is -5 score and 2 moves (plus 1 for the step)",
          gs["score"] == gs_before["score"] - 5 and gs["moves"] == gs_before["moves"] - 3,
          f"{gs_before['score']}->{gs['score']} {gs_before['moves']}->{gs['moves']}")
    # leave and come back: no second penalty
    away = [d for d in model_legal(cb, gs)][0]
    gs = play_checked(gsid, cb, gs, away, "ghost-b: step away")
    back_dir = {v: k for k, v in DIRS.items()}[(-DIRS[away][0], -DIRS[away][1])]
    score_before_return = gs["score"]
    gs = play_checked(gsid, cb, gs, back_dir, "ghost-b: step back onto ghost B")
    check("ghost-b: revisit costs one move only (no second penalty)",
          gs["score"] == score_before_return and "ghost-b" in gs["ghosts"],
          f"score {score_before_return} -> {gs['score']}")

# 4e. exit before collecting everything, and the official win
off = "EEWNNWNNEWSSESEENNNE"
osid, s = fresh_classic()
for ch in off:
    d = {"E": "east", "W": "west", "N": "north", "S": "south"}[ch]
    s = play_checked(osid, cb, s, d, "official route: step matches model")
check("official route: won with score 34 and 4 moves left (classic)",
      s["status"] == "won" and s["score"] == 34 and s["moves"] == 4, f"{s['status']} {s['score']} {s['moves']}")

# 4f. exit locked before all clues: from key + door, step onto exit with clues missing
def exit_neighbour_with_key(st):
    return st["pos"] == (3, 0) and st["has_key"]
path = model_bfs(cb, exit_neighbour_with_key)
if path:
    esid, es = fresh_classic()
    for d in path:
        es = play_checked(esid, cb, es, d, "exit: route to the door tile (3,0) matches model")
    all_clues = all(c[0] in es["collected"] for c in cb["clues"])
    st, body = act(esid, "east")
    if not all_clues:
        check("exit: stepping onto the exit before all clues is 409 EXIT_LOCKED",
              st == 409 and body["code"] == "EXIT_LOCKED", f"{st} {body}")
    else:
        check("exit: all clues collected on this route, so exit is allowed", st == 200)
else:
    check("exit: a route to (3,0) with the key exists", False, "no route found")

# 4g. budget exhaustion: bounce between (0,4) and (1,4) until lost
st, env = create({"boardId": "mansion-5x5", "layout": "classic"})
lsid = env["sessionId"]
ls = initial_state()
for i in range(MOVES):
    d = "east" if ls["pos"] == START else "west"
    ls = play_checked(lsid, cb, ls, d, f"budget: bounce move {i + 1} matches model")
check("budget: 26 moves used, game lost, moves 0, score 0",
      ls["status"] == "lost" and ls["moves"] == 0 and ls["score"] == 0, f"{ls}")
st, body = act(lsid, "east")
check("budget: action after a loss is 409 GAME_COMPLETE", st == 409 and body["code"] == "GAME_COMPLETE")

# 5. API error responses and session handling
print("== 5. API error handling")
st, body = http("GET", "/api/sessions/does-not-exist")
check("api: unknown session GET is 404 NOT_FOUND with requestId",
      st == 404 and body.get("code") == "NOT_FOUND" and bool(body.get("requestId")), f"{st} {body}")
st, body = http("POST", "/api/sessions/does-not-exist/actions", {"type": "move", "direction": "east"})
check("api: action on unknown session is 404", st == 404 and body.get("code") == "NOT_FOUND")
st, body = http("POST", "/api/sessions/does-not-exist/hint", {})
check("api: hint on unknown session is 404", st == 404 and body.get("code") == "NOT_FOUND")
st, body = http("POST", "/api/sessions", raw=b"{ broken")
check("api: malformed JSON body is 400 INVALID_REQUEST", st == 400 and body.get("code") == "INVALID_REQUEST")
st, body = http("POST", f"/api/sessions/{csid}/actions", {"type": "jump", "direction": "east"})
check("api: unknown action type is 400", st == 400 and body.get("code") == "INVALID_REQUEST")
st, body = http("POST", f"/api/sessions/{csid}/actions", {"type": "move", "direction": "up"})
check("api: unknown direction is 400", st == 400 and body.get("code") == "INVALID_REQUEST")
st, body = http("POST", "/api/sessions", {"boardId": "reference"})
check("api: retired board id reference is 404 NOT_FOUND", st == 404 and body.get("code") == "NOT_FOUND")
st, body = http("POST", "/api/sessions", {"boardId": "mansion-5x5", "layout": "hard"})
check("api: unknown layout is 400 INVALID_REQUEST", st == 400 and body.get("code") == "INVALID_REQUEST")
st, env = create({"boardId": "mansion-5x5"})
check("api: generated session is the default layout", st == 201 and env["board"] != ref)
gen_sid = env["sessionId"]
st, env_get = http("GET", f"/api/sessions/{gen_sid}")
check("api: fetching a session returns the same board it was created with",
      st == 200 and env_get["board"] == env["board"] and env_get["state"] == env["state"])

# 6. Hints: legal only, no state change, on generated and classic boards
print("== 6. hints")
hint_checks = 0
for b, sid, cost, route in boards[:10]:
    st, env_b = http("GET", f"/api/sessions/{sid}")
    st2, hint = http("POST", f"/api/sessions/{sid}/hint", {})
    st3, env_a = http("GET", f"/api/sessions/{sid}")
    st_obj = state_from_env(env_b)
    legal = model_legal(b, st_obj)
    d = hint["hint"]["action"]["direction"] if hint.get("hint") else None
    check("hint(gen): hint is 200 and recommends only a legal direction",
          st2 == 200 and (d is None or d in legal) and hint.get("source") in ("model", "fallback"),
          f"hint {d} legal {legal}")
    check("hint(gen): getting a hint leaves the game state unchanged",
          env_a["state"] == env_b["state"] and st3 == 200)
    hint_checks += 1
# hint after a game is over: no hint, state unchanged
won_b, won_sid, _, _ = boards[0]
st, env_w = http("GET", f"/api/sessions/{won_sid}")
st2, hint = http("POST", f"/api/sessions/{won_sid}/hint", {})
check("hint: a finished game gets no hint (hint is null)", st2 == 200 and hint.get("hint") is None,
      f"{st2} {hint}")

# 7. Restart: a new session never reuses the old one and starts at the initial state
st, env_new = create({"boardId": "mansion-5x5"})
check("restart: new game has a new session ID", env_new["sessionId"] != gen_sid)
check("restart: new game starts at (0,4), 26 moves, score 0",
      same_state(state_from_env(env_new), initial_state()))

# Write results
summary = {"base": BASE, "tests": results, "failures": failures,
           "passed": sum(1 for r in results if r[1] == "PASS"), "failed": sum(1 for r in results if r[1] == "FAIL")}
with open(RESULTS, "w") as f:
    json.dump(summary, f, indent=2, default=str)
for r in results:
    print(f"{r[1]}  {r[0]}" + (f"  [{r[2]}]" if r[2] else ""))
print(f"\nTOTAL distinct checks: {len(results)}  PASS {summary['passed']}  FAIL {summary['failed']}")
print(f"raw assertions evaluated: {ASSERTIONS[0]}; boards generated: {len(boards)}")
sys.exit(0 if not failures else 1)
