using System.Net.Http.Json;
using System.Text.Json;
using System.Text.Json.Nodes;
using Academy.Rules.Mansion;

namespace Academy.Api;

/// <summary>
/// Supplied adapter to the existing local Week 3 hint server (HINT_URL, default http://127.0.0.1:5056).
/// The C# engine computes the legal directions and sends them with the request. The hint server chooses
/// only among those directions (decision C) and never receives the board or the rules. Falls back
/// deterministically (first permitted direction in N, E, S, W order, or null). No live model, no keys.
/// P5 owned: the reply is checked against the envelope contract before it reaches the page; any reply
/// that is malformed or violates the contract is treated as an unavailable hint service (null).
/// </summary>
public sealed class HintClient(HttpClient http, ILogger<HintClient> log)
{
    public async Task<JsonObject?> AskAsync(HintContext context, string requestId)
    {
        try
        {
            using var request = new HttpRequestMessage(HttpMethod.Post, "/api/hint")
            {
                Content = JsonContent.Create(new
                {
                    permittedDirections = context.PermittedDirections,
                    position = context.Position,
                    target = context.Target,
                    stateVersion = context.StateVersion,
                }, options: SessionMapping.Json),
            };
            request.Headers.Add("X-Request-Id", requestId);
            using var response = await http.SendAsync(request);
            if (!response.IsSuccessStatusCode)
            {
                log.LogWarning("Hint server returned {Status} for {RequestId}", (int)response.StatusCode, requestId);
                return null;
            }
            var reply = await response.Content.ReadFromJsonAsync<JsonObject>();
            if (!IsValidEnvelope(reply, context.PermittedDirections))
            {
                log.LogWarning("Hint server reply for {RequestId} violated the envelope contract", requestId);
                return null;
            }
            return reply;
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException)
        {
            // A stopped hint process is HINT_UNAVAILABLE, not a model timeout (that is handled by the hint server).
            log.LogWarning("Hint server unavailable for {RequestId}: {Reason}", requestId, ex.Message);
            return null;
        }
        catch (JsonException ex)
        {
            // Body is not JSON, or is JSON but not an object (for example an array): malformed reply.
            log.LogWarning("Hint server reply for {RequestId} was malformed: {Reason}", requestId, ex.Message);
            return null;
        }
    }

    /// <summary>
    /// Checks the W3.07 envelope the page relies on: source is "model" or "fallback"; hint is null (no
    /// permitted move) or { action: { type: "move", direction }, explanation: 1-160 characters }, where the
    /// direction is one of the C# server's permitted directions for the stored state.
    /// </summary>
    public static bool IsValidEnvelope(JsonObject? reply, IReadOnlyList<string> permittedDirections)
    {
        if (reply is null) return false;
        if (!reply.TryGetPropertyValue("source", out var sourceNode) || sourceNode is not JsonValue sourceValue
            || !sourceValue.TryGetValue<string>(out var source) || source is not ("model" or "fallback"))
        {
            return false;
        }
        if (!reply.TryGetPropertyValue("hint", out var hintNode)) return false;
        if (hintNode is null) return true;
        if (hintNode is not JsonObject hint) return false;

        if (hint["action"] is not JsonObject action) return false;
        if (!TryString(action, "type", out var type) || type != "move") return false;
        if (!TryString(action, "direction", out var direction)) return false;
        if (!permittedDirections.Contains(direction)) return false;

        if (!TryString(hint, "explanation", out var explanation)) return false;
        return explanation.Length is >= 1 and <= 160;
    }

    private static bool TryString(JsonObject obj, string name, out string value)
    {
        value = "";
        if (!obj.TryGetPropertyValue(name, out var node) || node is not JsonValue jsonValue) return false;
        return jsonValue.TryGetValue<string>(out value!);
    }
}

public static class HintRegistration
{
    public static IServiceCollection AddHintAdapter(this IServiceCollection services, IConfiguration config)
    {
        var url = config["HINT_URL"] ?? "http://127.0.0.1:5056";
        services.AddHttpClient<HintClient>(client =>
        {
            client.BaseAddress = new Uri(url);
            client.Timeout = TimeSpan.FromSeconds(5);
        });
        return services;
    }
}
