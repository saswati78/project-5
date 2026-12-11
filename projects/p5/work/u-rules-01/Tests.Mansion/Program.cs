using System.Net.Http.Json;
using System.Text;
using System.Text.Json.Nodes;
using static FixtureSupport;

// Haunted Mansion HTTP tests H1-H16 (docs/TEST-PLAN-MANSION.md §2).
// Written BEFORE the mansion API exists. Each test runs on its own, so one failure does not hide the others.
// Route letters: N, S, E, W. Official winning route (20 actions, ghost A once, ghost B untouched):
//   E E W N N W N N E W S S E S E E N N N E

var client = CreateClient();
var results = new List<(string Id, string Outcome, string Note)>();

async Task Run(string id, string what, Func<Task> body)
{
    Console.WriteLine($"\n{id}: {what}");
    try
    {
        await body();
        results.Add((id, "PASS", ""));
    }
    catch (Exception e)
    {
        Console.WriteLine($"  FAIL {e.Message}");
        results.Add((id, "FAIL", e.Message));
    }
}

void Skip(string id, string what, string reason)
{
    Console.WriteLine($"\n{id}: {what}\n  SKIP {reason}");
    results.Add((id, "SKIP", reason));
}

static string Dir(char c) => c switch
{
    'N' => "north",
    'S' => "south",
    'E' => "east",
    'W' => "west",
    _ => throw new ArgumentException($"unknown letter {c}"),
};

async Task<(string Id, JsonNode Envelope)> NewMansion()
{
    var created = await client.PostAsJsonAsync("/api/sessions", new { boardId = "mansion-5x5" });
    Check((int)created.StatusCode == 201, "create mansion session returns 201");
    var env = await ReadJsonAsync(created);
    return (env["sessionId"]!.GetValue<string>(), env);
}

// Sends each letter; every step must return 200. Returns the last confirmed envelope.
async Task<JsonNode> Play(string id, string letters)
{
    JsonNode? last = null;
    foreach (var c in letters.Replace(" ", ""))
    {
        var step = await MoveAsync(client, id, Dir(c));
        Check((int)step.StatusCode == 200, $"move {c} returns 200");
        last = await ReadJsonAsync(step);
    }
    return last!;
}

void CheckState(JsonNode state, int x, int y, int moves, int score, string status)
{
    Check(state["position"]!["x"]!.GetValue<int>() == x && state["position"]!["y"]!.GetValue<int>() == y,
        $"position is ({x},{y})");
    Check(state["movesRemaining"]!.GetValue<int>() == moves, $"movesRemaining is {moves}");
    Check(state["score"]!.GetValue<int>() == score, $"score is {score}");
    Check(state["status"]!.GetValue<string>() == status, $"status is {status}");
}

// Ghost ids (sorted) recorded in the stored state.
static List<string> Ghosts(JsonNode state) =>
    state["ghostsEncountered"]!.AsArray().Select(n => n!.GetValue<string>()).OrderBy(x => x).ToList();

// ---- H1 ------------------------------------------------------------------------------------------
await Run("H1", "POST /api/sessions mansion-5x5 returns 201 with the initial state (U1)", async () =>
{
    var (id, env) = await NewMansion();
    Check(env["boardId"]!.GetValue<string>() == "mansion-5x5", "envelope boardId is mansion-5x5");
    var s = env["state"]!;
    CheckState(s, 0, 4, 26, 0, "playing");
    Check(s["hasKey"]!.GetValue<bool>() == false, "hasKey is false");
    Check(s["doorOpen"]!.GetValue<bool>() == false, "doorOpen is false");
    Check(s["collected"]!.AsArray().Count == 0, "collected is empty");
    Check(s["ghostsEncountered"]!.AsArray().Count == 0, "ghostsEncountered is empty");
    Check(!string.IsNullOrEmpty(id), "sessionId is present");
});

// ---- H2 ------------------------------------------------------------------------------------------
await Run("H2", "GET /api/boards/mansion-5x5 returns the approved board (API §2)", async () =>
{
    var response = await client.GetAsync("/api/boards/mansion-5x5");
    Check((int)response.StatusCode == 200, "board returns 200");
    var b = await ReadJsonAsync(response);
    Check(b["id"]!.GetValue<string>() == "mansion-5x5", "id is mansion-5x5");
    Check(b["width"]!.GetValue<int>() == 5 && b["height"]!.GetValue<int>() == 5, "5 by 5");
    Check(b["start"]!["x"]!.GetValue<int>() == 0 && b["start"]!["y"]!.GetValue<int>() == 4, "start is (0,4)");
    Check(b["exit"]!["x"]!.GetValue<int>() == 4 && b["exit"]!["y"]!.GetValue<int>() == 0, "exit is (4,0)");
    Check(b["walls"]!.AsArray().Count == 7, "seven walls, including (4,1)");
    Check(b["clues"]!.AsArray().Count == 3 && b["clues"]!.AsArray().All(c => c!["value"]!.GetValue<int>() == 10),
        "three clues worth 10");
    Check(b["key"]!["id"]!.GetValue<string>() == "key" && b["key"]!["value"]!.GetValue<int>() == 5, "key worth 5");
    Check(b["doors"]!.AsArray().Count == 1, "one locked door");
    Check(b["ghosts"]!.AsArray().Count == 2
        && b["ghosts"]!.AsArray().All(g => g!["penalty"]!["moves"]!.GetValue<int>() == 2
            && g!["penalty"]!["score"]!.GetValue<int>() == 5), "two ghosts, each penalty 2 moves and 5 score");
    Check(b["initialMoves"]!.GetValue<int>() == 26, "initialMoves is 26");
    Check(b["winBonusPerMove"]!.GetValue<int>() == 1, "winBonusPerMove is 1");
});

// ---- H3 ------------------------------------------------------------------------------------------
JsonNode? winEnvelope = null;
string? winId = null;
await Run("H3", "full winning route through HTTP ends won, score 34, 4 moves left (U22)", async () =>
{
    var (id, _) = await NewMansion();
    winId = id;
    winEnvelope = await Play(id, "E E W N N W N N E W S S E S E E N N N E");
    CheckState(winEnvelope["state"]!, 4, 0, 4, 34, "won");
});

// ---- H4 ------------------------------------------------------------------------------------------
await Run("H4", "GET after the win equals the won envelope", async () =>
{
    Check(winId is not null && winEnvelope is not null, "H3 produced a won session");
    Check(JsonNode.DeepEquals(winEnvelope, await GetSessionAsync(client, winId!)), "GET equals the won envelope");
});

// ---- H5 ------------------------------------------------------------------------------------------
await Run("H5", "move into a wall returns 409 ILLEGAL_ACTION and stores nothing (U5)", async () =>
{
    var (id, _) = await NewMansion();
    var before = await Play(id, "E N N"); // at (1,2); north is the wall at (1,1)
    var step = await MoveAsync(client, id, "north");
    Check((int)step.StatusCode == 409, "wall move returns 409");
    CheckError(await ReadJsonAsync(step), "ILLEGAL_ACTION", "wall move");
    Check(JsonNode.DeepEquals(before, await GetSessionAsync(client, id)), "GET after the wall move is unchanged");
});

// ---- H6 ------------------------------------------------------------------------------------------
await Run("H6", "move into the locked door without the key returns 409 DOOR_LOCKED (U6)", async () =>
{
    var (id, _) = await NewMansion();
    var before = await Play(id, "E N E E N N"); // at (3,1), no key
    var step = await MoveAsync(client, id, "north");
    Check((int)step.StatusCode == 409, "door move returns 409");
    CheckError(await ReadJsonAsync(step), "DOOR_LOCKED", "door move without key");
    Check(JsonNode.DeepEquals(before, await GetSessionAsync(client, id)), "GET after the door rejection is unchanged");
});

// ---- H7 ------------------------------------------------------------------------------------------
await Run("H7", "exit with fewer than three clues returns 409 EXIT_LOCKED (U10)", async () =>
{
    var (id, _) = await NewMansion();
    var before = await Play(id, "E E W N E E N N N"); // key, clue-3, door open; clue-1 and clue-2 missing
    Check(before["state"]!["doorOpen"]!.GetValue<bool>(), "door is open before the exit attempt");
    var step = await MoveAsync(client, id, "east");
    Check((int)step.StatusCode == 409, "exit move returns 409");
    CheckError(await ReadJsonAsync(step), "EXIT_LOCKED", "exit with fewer than three clues");
    Check(JsonNode.DeepEquals(before, await GetSessionAsync(client, id)), "GET after the exit rejection is unchanged");
});

// ---- H8 ------------------------------------------------------------------------------------------
await Run("H8", "malformed JSON, wrong type and unknown direction return 400 INVALID_REQUEST", async () =>
{
    var (id, env) = await NewMansion();
    var malformed = await client.PostAsync($"/api/sessions/{id}/actions", new StringContent("{", Encoding.UTF8, "application/json"));
    Check((int)malformed.StatusCode == 400, "malformed JSON returns 400");
    CheckError(await ReadJsonAsync(malformed), "INVALID_REQUEST", "malformed JSON");

    var wrongType = await client.PostAsJsonAsync($"/api/sessions/{id}/actions", new { type = "jump", direction = "east" });
    Check((int)wrongType.StatusCode == 400, "wrong type returns 400");
    CheckError(await ReadJsonAsync(wrongType), "INVALID_REQUEST", "wrong type");

    var unknown = await MoveAsync(client, id, "up");
    Check((int)unknown.StatusCode == 400, "unknown direction returns 400");
    CheckError(await ReadJsonAsync(unknown), "INVALID_REQUEST", "unknown direction");

    Check(JsonNode.DeepEquals(env, await GetSessionAsync(client, id)), "GET after all invalid requests equals the start");
});

// ---- H9 ------------------------------------------------------------------------------------------
await Run("H9", "a move after the win returns 409 GAME_COMPLETE and stores nothing (U14)", async () =>
{
    Check(winId is not null && winEnvelope is not null, "H3 produced a won session");
    var step = await MoveAsync(client, winId!, "west");
    Check((int)step.StatusCode == 409, "move after win returns 409");
    CheckError(await ReadJsonAsync(step), "GAME_COMPLETE", "move after win");
    Check(JsonNode.DeepEquals(winEnvelope, await GetSessionAsync(client, winId!)), "GET after the rejected move equals the won envelope");
});

// ---- H10 -----------------------------------------------------------------------------------------
await Run("H10", "twenty-six moves without reaching the exit end lost; the next move returns GAME_COMPLETE (U13, U14)", async () =>
{
    var (id, _) = await NewMansion();
    // 13 pairs of E W: 26 single moves, no ghost, no clue, no key.
    var lost = await Play(id, string.Concat(Enumerable.Repeat("E W ", 13)));
    CheckState(lost["state"]!, 0, 4, 0, 0, "lost");

    var step = await MoveAsync(client, id, "east");
    Check((int)step.StatusCode == 409, "move after loss returns 409");
    CheckError(await ReadJsonAsync(step), "GAME_COMPLETE", "move after loss");
    Check(JsonNode.DeepEquals(lost, await GetSessionAsync(client, id)), "GET after the loss equals the lost envelope");
});

// ---- H11 -----------------------------------------------------------------------------------------
await Run("H11", "Ghost A: first entry costs 3 moves and 5 score; revisit costs 1 move and no penalty (U15, U16)", async () =>
{
    var (id, _) = await NewMansion();
    var atEdge = await Play(id, "E N");
    CheckState(atEdge["state"]!, 1, 3, 24, 0, "playing");

    var first = await Play(id, "E");
    CheckState(first["state"]!, 2, 3, 21, -5, "playing");
    Check(Ghosts(first["state"]!).SequenceEqual(new[] { "ghost-a" }), "ghost-a recorded after the first entry");

    var away = await Play(id, "W");
    CheckState(away["state"]!, 1, 3, 20, -5, "playing");

    var revisit = await Play(id, "E");
    CheckState(revisit["state"]!, 2, 3, 19, -5, "playing");
    Check(Ghosts(revisit["state"]!).SequenceEqual(new[] { "ghost-a" }), "ghost-a still recorded once");
});

// ---- H12 -----------------------------------------------------------------------------------------
await Run("H12", "Ghost B: first entry costs 3 moves and 5 score once (U17)", async () =>
{
    var (id, _) = await NewMansion();
    var beforeB = await Play(id, "E N E E E"); // through ghost A (penalty) and clue-3
    CheckState(beforeB["state"]!, 4, 3, 19, 5, "playing");

    var atB = await Play(id, "N");
    CheckState(atB["state"]!, 4, 2, 16, 0, "playing");
    Check(Ghosts(atB["state"]!).Contains("ghost-b"), "ghost-b recorded on the first entry");
});

// ---- H13 -----------------------------------------------------------------------------------------
await Run("H13", "winning route that never enters Ghost B wins with score 34 and only ghost-a recorded (U20)", async () =>
{
    var (id, _) = await NewMansion();
    var won = await Play(id, "E E W N N W N N E W S S E S E E N N N E");
    CheckState(won["state"]!, 4, 0, 4, 34, "won");
    Check(Ghosts(won["state"]!).SequenceEqual(new[] { "ghost-a" }), "only ghost-a recorded");
});

// ---- H14 -----------------------------------------------------------------------------------------
if (Environment.GetEnvironmentVariable("TRAINING_FAILURES") == "1")
{
    await Run("H14", "save failure on a mansion move returns 500 SAVE_FAILED and keeps the last confirmed state (P5)", async () =>
    {
        var (id, _) = await NewMansion();
        var confirmed = await Play(id, "E");
        var request = new HttpRequestMessage(HttpMethod.Post, $"/api/sessions/{id}/actions")
        {
            Content = JsonContent.Create(new { type = "move", direction = "east" }),
        };
        request.Headers.Add("X-Training-Failure", "after-write");
        var failed = await client.SendAsync(request);
        Check((int)failed.StatusCode == 500, "after-write failure returns 500");
        CheckError(await ReadJsonAsync(failed), "SAVE_FAILED", "after-write failure");
        Check(JsonNode.DeepEquals(confirmed, await GetSessionAsync(client, id)), "GET equals the last confirmed envelope");
    });
}
else
{
    Skip("H14", "save failure on a mansion move", "TRAINING_FAILURES is not 1 (run.py serve sets it)");
}

// ---- H15 -----------------------------------------------------------------------------------------
await Run("H15", "unknown board id returns 404 NOT_FOUND on create and on board read", async () =>
{
    var created = await client.PostAsJsonAsync("/api/sessions", new { boardId = "not-a-board" });
    Check((int)created.StatusCode == 404, "create with unknown board returns 404");
    CheckError(await ReadJsonAsync(created), "NOT_FOUND", "unknown board on create");

    var board = await client.GetAsync("/api/boards/not-a-board");
    Check((int)board.StatusCode == 404, "board read with unknown id returns 404");
    CheckError(await ReadJsonAsync(board), "NOT_FOUND", "unknown board on read");
});

// ---- H16 -----------------------------------------------------------------------------------------
await Run("H16", "session load returns the identical envelope from a fresh connection (restart itself is R6)", async () =>
{
    var (id, _) = await NewMansion();
    var saved = await Play(id, "E E");
    using var fresh = new HttpClient { BaseAddress = client.BaseAddress, Timeout = TimeSpan.FromSeconds(20) };
    Check(JsonNode.DeepEquals(saved, await GetSessionAsync(fresh, id)), "fresh-connection GET equals the saved envelope");
});

// ---- J7 ------------------------------------------------------------------------------------------
// A hint after the game has finished: no move is permitted, so the C# server sends an empty list and
// the hint service must answer hint null with source fallback. The stored state must not change.
await Run("J7", "hint after a finished mansion game is null with source fallback, and changes nothing", async () =>
{
    var (won, _) = await NewMansion();
    var wonEnvelope = await Play(won, "E E W N N W N N E W S S E S E E N N N E");
    Check(wonEnvelope["state"]!["status"]!.GetValue<string>() == "won", "game is won before the hint request");
    var wonHint = await client.PostAsJsonAsync($"/api/sessions/{won}/hint", new { });
    Check((int)wonHint.StatusCode == 200, "hint after the win returns 200");
    var wonBody = await ReadJsonAsync(wonHint);
    Check(wonBody["hint"] is null, "hint after the win is null");
    Check(wonBody["source"]!.GetValue<string>() == "fallback", "source after the win is fallback");
    Check(JsonNode.DeepEquals(wonEnvelope, await GetSessionAsync(client, won)), "the won state is unchanged by the hint");

    var (lost, _) = await NewMansion();
    var lostEnvelope = await Play(lost, string.Concat(Enumerable.Repeat("E W ", 13)));
    Check(lostEnvelope["state"]!["status"]!.GetValue<string>() == "lost", "game is lost before the hint request");
    var lostHint = await client.PostAsJsonAsync($"/api/sessions/{lost}/hint", new { });
    Check((int)lostHint.StatusCode == 200, "hint after the loss returns 200");
    var lostBody = await ReadJsonAsync(lostHint);
    Check(lostBody["hint"] is null && lostBody["source"]!.GetValue<string>() == "fallback",
        "hint after the loss is null with source fallback");
    Check(JsonNode.DeepEquals(lostEnvelope, await GetSessionAsync(client, lost)), "the lost state is unchanged by the hint");
});

// ---- Summary -------------------------------------------------------------------------------------
Console.WriteLine("\n==== Haunted Mansion HTTP tests H1-H16 ====");
foreach (var r in results)
    Console.WriteLine($"{r.Id,-4} {r.Outcome,-5} {r.Note}");
var pass = results.Count(r => r.Outcome == "PASS");
var fail = results.Count(r => r.Outcome == "FAIL");
var skip = results.Count(r => r.Outcome == "SKIP");
Console.WriteLine($"\nPASS {pass}  FAIL {fail}  SKIP {skip}  (total {results.Count})");
return fail == 0 ? 0 : 1;
