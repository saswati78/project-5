#!/usr/bin/env python3
"""Independent rules model (copied from verify_api.py) used as a helper by the browser check. Reads JSON on stdin."""
import heapq, json, random, sys
DIRS = {"north": (0, -1), "east": (1, 0), "south": (0, 1), "west": (-1, 0)}
START = (0, 4)
MOVES = 26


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



def to_json_state(s):
    return {"pos": list(s["pos"]), "moves": s["moves"], "score": s["score"], "collected": sorted(s["collected"]),
            "has_key": s["has_key"], "door_open": s["door_open"], "ghosts": sorted(s["ghosts"]), "status": s["status"]}


def from_json_state(j):
    return {"pos": tuple(j["pos"]), "moves": j["moves"], "score": j["score"], "collected": frozenset(j["collected"]),
            "has_key": j["has_key"], "door_open": j["door_open"], "ghosts": frozenset(j["ghosts"]), "status": j["status"]}


def main():
    req = json.loads(sys.stdin.read())
    b = parse_board(req["board"])
    cmd = req["cmd"]
    if cmd == "solve":
        cost, route = model_solve(b)
        s = initial_state()
        states = []
        for d in route or []:
            ok, _, s = model_step(b, s, d)
            states.append({"direction": d, "state": to_json_state(s)})
        out = {"cost": cost, "route": route, "states": states}
    elif cmd == "expect":
        s = from_json_state(req["state"]) if req.get("state") else initial_state()
        states = []
        for d in req["directions"]:
            ok, reason, s = model_step(b, s, d)
            states.append({"direction": d, "accepted": ok, "reason": reason, "state": to_json_state(s)})
        out = {"states": states}
    elif cmd == "legal":
        s = from_json_state(req["state"])
        out = {"legal": model_legal(b, s)}
    elif cmd == "walk":
        rng = random.Random(req["seed"])
        s = initial_state()
        dirs = []
        for _ in range(req.get("max", 60)):
            if s["status"] != "playing":
                break
            legal = model_legal(b, s)
            if not legal:
                break
            d = rng.choice(legal)
            dirs.append(d)
            _, _, s = model_step(b, s, d)
        out = {"directions": dirs, "end": to_json_state(s)}
    else:
        raise SystemExit("unknown command " + cmd)
    print(json.dumps(out))


if __name__ == "__main__":
    main()
