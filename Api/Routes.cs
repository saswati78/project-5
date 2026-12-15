using System.Text.Json;
using Academy.Rules.Mansion;

namespace Academy.Api;

/// <summary>HTTP handlers. Routes parse bodies and choose responses; rules and storage are injected.</summary>
public static class Routes
{
    public static void Map(WebApplication app)
    {
        app.MapGet("/api/boards/{id}", GetBoard);
        app.MapPost("/api/sessions", Create);
        app.MapGet("/api/sessions/{id}", Get);
        app.MapPost("/api/sessions/{id}/actions", Act);
        app.MapPost("/api/sessions/{id}/hint", Hint);
    }

    /// <summary>GET /api/boards/{id}: the approved fixed board (the reference layout). Each game has its own board; see the session envelope.</summary>
    public static IResult GetBoard(string id, HttpContext context) =>
        Boards.Get(id) is { } engine
            ? Results.Json(engine.BoardDocument(engine.ClassicBoard), SessionMapping.Json)
            : Error(context, 404, "NOT_FOUND", "Board not found");

    /// <summary>
    /// POST /api/sessions { "boardId": "mansion-5x5", "layout": "generated" | "classic" } -> 201 + Location + envelope.
    /// layout defaults to "generated": every new game gets its own random arrangement. "classic" is the fixed
    /// approved board (used by the scripted tests). Optional previousSessionId: a generated layout that repeats
    /// that session's layout is regenerated (an unknown or other-board ID is ignored).
    /// </summary>
    public static async Task<IResult> Create(HttpContext context, ISessionStore store)
    {
        // Supplied board validation.
        var body = await RequestParser.ReadObjectAsync(context);
        if (body is null) return Error(context, 400, "INVALID_REQUEST", "Body must be a JSON object.");
        if (!RequestParser.TryGetString(body.Value, "boardId", out var boardId))
            return Error(context, 400, "INVALID_REQUEST", "boardId must be a string.");
        if (Boards.Get(boardId) is not { } engine) return Error(context, 404, "NOT_FOUND", "Board not found");

        var layout = "generated";
        if (body.Value.TryGetProperty("layout", out _)
            && !RequestParser.TryGetString(body.Value, "layout", out layout))
        {
            return Error(context, 400, "INVALID_REQUEST", "layout must be a string: generated or classic.");
        }
        if (layout is not ("generated" or "classic"))
        {
            return Error(context, 400, "INVALID_REQUEST", "layout must be generated or classic.");
        }

        // Optional previousSessionId: the new game's layout must differ from that game's board (no repeat).
        Session? previous = null;
        if (body.Value.TryGetProperty("previousSessionId", out _))
        {
            if (!RequestParser.TryGetString(body.Value, "previousSessionId", out var previousId))
                return Error(context, 400, "INVALID_REQUEST", "previousSessionId must be a string.");
            try
            {
                var loaded = await store.LoadAsync(previousId);
                if (loaded is not null && loaded.BoardId == boardId) previous = loaded;
            }
            catch (RetiredBoardException)
            {
                // A retired row is not a previous game for this board. The new game is created without it.
            }
        }

        var board = layout == "classic" ? engine.ClassicBoard : engine.NewBoard(Random.Shared, previous?.Board);
        var session = new Session(Guid.NewGuid().ToString("N"), boardId, engine.Start(board), board);

        await store.SaveAsync(session);
        return Results.Created($"/api/sessions/{session.SessionId}", SessionMapping.Envelope(session));
    }

    /// <summary>GET /api/sessions/{id} -> 200 envelope or 404 NOT_FOUND.</summary>
    public static async Task<IResult> Get(string id, HttpContext context, ISessionStore store)
    {
        var session = await store.LoadAsync(id);
        return session is null
            ? Error(context, 404, "NOT_FOUND", "Session not found")
            : Results.Ok(SessionMapping.Envelope(session));
    }

    /// <summary>POST /api/sessions/{id}/actions { "type": "move", "direction": "east" }.</summary>
    public static async Task<IResult> Act(
        string id, HttpContext context, ISessionStore store, TrainingFailures failures)
    {
        // Supplied input-shape validation: string type "move" and a known direction.
        var body = await RequestParser.ReadObjectAsync(context);
        if (body is null
            || !RequestParser.TryGetString(body.Value, "type", out var type) || type != "move"
            || !RequestParser.TryGetString(body.Value, "direction", out var direction)
            || !MansionRules.Directions.ContainsKey(direction))
        {
            return Error(context, 400, "INVALID_REQUEST", "Expected { \"type\": \"move\", \"direction\": \"north|east|south|west\" }.");
        }

        // Supplied load of the authoritative session.
        var session = await store.LoadAsync(id);
        if (session is null) return Error(context, 404, "NOT_FOUND", "Session not found");

        // Supplied training-failure flag (TRAINING_FAILURES=1 and X-Training-Failure: after-write).
        var failAfterWrite = failures.Requested(context);

        var engine = Boards.Get(session.BoardId)
            ?? throw new InvalidOperationException($"Session {session.SessionId} uses unknown board {session.BoardId}.");
        var result = engine.Apply(session.Board, session.State, new MoveAction(type, direction));

        if (!result.Accepted) return Error(context, 409, result.Reason!, "Move rejected; confirmed state is unchanged.");

        var updated = session with { State = result.State };
        await store.SaveAsync(updated, failAfterWrite);
        return Results.Ok(SessionMapping.Envelope(updated));
    }

    /// <summary>
    /// POST /api/sessions/{id}/hint: loads the authoritative session, computes the legal directions with the
    /// board's C# engine and sends only those directions, the position and a target to the hint server. Any
    /// client-supplied state in the body is ignored. Advice never applies an action, so nothing is saved here.
    /// </summary>
    public static async Task<IResult> Hint(string id, HttpContext context, ISessionStore store, HintClient hints)
    {
        var session = await store.LoadAsync(id);
        if (session is null) return Error(context, 404, "NOT_FOUND", "Session not found");

        var engine = Boards.Get(session.BoardId)
            ?? throw new InvalidOperationException($"Session {session.SessionId} uses unknown board {session.BoardId}.");
        // The legal moves come from the C# engine. The hint service only chooses among them (decision C).
        var reply = await hints.AskAsync(engine.HintFor(session.Board, session.State), context.TraceIdentifier);
        if (reply is null)
            return Error(context, 503, "HINT_UNAVAILABLE", "The hint service is unavailable; game state is unchanged.");

        reply["requestId"] = context.TraceIdentifier;
        return Results.Json(reply);
    }

    /// <summary>Every error carries code, message and the request's correlation ID.</summary>
    public static IResult Error(HttpContext context, int status, string code, string message) =>
        Results.Json(new ErrorBody(code, message, context.TraceIdentifier), SessionMapping.Json, statusCode: status);
}

/// <summary>Supplied parser: reads a JSON object body and checks field kinds.</summary>
public static class RequestParser
{
    public static async Task<JsonElement?> ReadObjectAsync(HttpContext context)
    {
        try
        {
            using var doc = await JsonDocument.ParseAsync(context.Request.Body);
            return doc.RootElement.ValueKind == JsonValueKind.Object ? doc.RootElement.Clone() : null;
        }
        catch (JsonException)
        {
            return null; // broken JSON (for example a lone "{") is a 400, not a 500
        }
    }

    public static bool TryGetString(JsonElement body, string name, out string value)
    {
        value = "";
        if (!body.TryGetProperty(name, out var prop) || prop.ValueKind != JsonValueKind.String) return false;
        value = prop.GetString()!;
        return true;
    }
}
