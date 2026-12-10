using System.Net.Http.Json;
using System.Text;
using System.Text.Json.Nodes;
using static FixtureSupport;

// HTTP integration tests: routing, JSON parsing, dependency injection, the real rule library and the
// SQLite store, through a real local Kestrel process. Run with run.py (it supplies BASE_URL).

var client = CreateClient();

// --- Supplied accepted flow ---------------------------------------------------------------------
var created = await client.PostAsJsonAsync("/api/sessions", new { boardId = "reference" });
Check((int)created.StatusCode == 201, "create returns 201");
var session = await ReadJsonAsync(created);
var id = session["sessionId"]!.GetValue<string>();
Check(JsonNode.DeepEquals(session["state"], FixtureState("F01")), "created state equals F01");

var east = await MoveAsync(client, id, "east");
Check((int)east.StatusCode == 200, "legal East returns 200");
var confirmed = await ReadJsonAsync(east);
Check(confirmed["state"]!["position"]!["x"]!.GetValue<int>() == 1, "East moves to x=1");
Check(confirmed["state"]!["movesRemaining"]!.GetValue<int>() == 5, "East leaves five moves");
Check(JsonNode.DeepEquals(confirmed, await GetSessionAsync(client, id)), "subsequent GET equals the confirmed envelope");

// --- Rejected flow ------------------------------------------------------------------------------
// >>> W5.06 owned: domain rejection and malformed JSON assertions
// South after East hits the centre wall: 409 ILLEGAL_ACTION and nothing stored changes.
var south = await MoveAsync(client, id, "south");
Check((int)south.StatusCode == 409, "South into the wall returns 409");
CheckError(await ReadJsonAsync(south), "ILLEGAL_ACTION", "South into the wall");
Check(JsonNode.DeepEquals(confirmed, await GetSessionAsync(client, id)), "GET after the wall equals the confirmed envelope");

// Raw "{" cannot be produced by serialising an object, so StringContent is used.
var malformed = await client.PostAsync($"/api/sessions/{id}/actions",
    new StringContent("{", Encoding.UTF8, "application/json"));
Check((int)malformed.StatusCode == 400, "malformed JSON returns 400");
CheckError(await ReadJsonAsync(malformed), "INVALID_REQUEST", "malformed JSON");
Check(JsonNode.DeepEquals(confirmed, await GetSessionAsync(client, id)), "GET after malformed JSON equals the confirmed envelope");

// Independently chosen case: a well-formed body with an unknown direction is input, not a rule: 400.
var unknown = await MoveAsync(client, id, "up");
Check((int)unknown.StatusCode == 400, "unknown direction 'up' returns 400");
CheckError(await ReadJsonAsync(unknown), "INVALID_REQUEST", "unknown direction");
Check(JsonNode.DeepEquals(confirmed, await GetSessionAsync(client, id)), "GET after the unknown direction is unchanged");
// <<< W5.06 owned

// >>> P5 owned: completed-game rejection (win and loss) --------------------------------------------
// Win: East, East, South, South reaches the exit with score 10. The next action is rejected with 409
// GAME_COMPLETE, carries a requestId, and the stored envelope is unchanged.
var winCreated = await ReadJsonAsync(await client.PostAsJsonAsync("/api/sessions", new { boardId = "reference" }));
var winId = winCreated["sessionId"]!.GetValue<string>();
JsonNode? winEnvelope = null;
foreach (var direction in new[] { "east", "east", "south", "south" })
{
    var step = await MoveAsync(client, winId, direction);
    Check((int)step.StatusCode == 200, $"win sequence: {direction} returns 200");
    winEnvelope = await ReadJsonAsync(step);
}
Check(winEnvelope!["state"]!["status"]!.GetValue<string>() == "won", "win sequence ends with status won");
Check(winEnvelope["state"]!["score"]!.GetValue<int>() == 10, "win sequence ends with score 10");
Check(JsonNode.DeepEquals(winEnvelope, await GetSessionAsync(client, winId)), "GET after the win equals the won envelope");

var afterWin = await MoveAsync(client, winId, "west");
Check((int)afterWin.StatusCode == 409, "move after the win returns 409");
CheckError(await ReadJsonAsync(afterWin), "GAME_COMPLETE", "move after the win");
Check(JsonNode.DeepEquals(winEnvelope, await GetSessionAsync(client, winId)), "GET after the rejected move after the win is unchanged");

// Loss: six moves that never reach the exit (East, West, East, West, East, West) use the whole budget.
var lossCreated = await ReadJsonAsync(await client.PostAsJsonAsync("/api/sessions", new { boardId = "reference" }));
var lossId = lossCreated["sessionId"]!.GetValue<string>();
JsonNode? lossEnvelope = null;
foreach (var direction in new[] { "east", "west", "east", "west", "east", "west" })
{
    var step = await MoveAsync(client, lossId, direction);
    Check((int)step.StatusCode == 200, $"loss sequence: {direction} returns 200");
    lossEnvelope = await ReadJsonAsync(step);
}
Check(lossEnvelope!["state"]!["status"]!.GetValue<string>() == "lost", "loss sequence ends with status lost");
Check(lossEnvelope["state"]!["movesRemaining"]!.GetValue<int>() == 0, "loss sequence ends with zero moves");

var afterLoss = await MoveAsync(client, lossId, "east");
Check((int)afterLoss.StatusCode == 409, "move after the loss returns 409");
CheckError(await ReadJsonAsync(afterLoss), "GAME_COMPLETE", "move after the loss");
Check(JsonNode.DeepEquals(lossEnvelope, await GetSessionAsync(client, lossId)), "GET after the rejected move after the loss is unchanged");
// <<< P5 owned

// --- Supplied atomic save check (only when the host runs with TRAINING_FAILURES=1) ---------------
if (Environment.GetEnvironmentVariable("TRAINING_FAILURES") == "1")
{
    var request = new HttpRequestMessage(HttpMethod.Post, $"/api/sessions/{id}/actions")
    {
        Content = JsonContent.Create(new { type = "move", direction = "east" }),
    };
    request.Headers.Add("X-Training-Failure", "after-write");
    var failed = await client.SendAsync(request);
    Check((int)failed.StatusCode == 500, "after-write failure returns 500");
    CheckError(await ReadJsonAsync(failed), "SAVE_FAILED", "after-write failure");
    Check(JsonNode.DeepEquals(confirmed, await GetSessionAsync(client, id)), "GET after SAVE_FAILED keeps every confirmed field");
}

Console.WriteLine($"PASS HTTP integration tests (session {id})");
return 0;
