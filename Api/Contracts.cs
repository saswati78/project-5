using System.Text.Json.Serialization;

namespace Academy.Api;

/// <summary>
/// A stored game: its session ID, the board game type, the authoritative state and the board this session
/// plays (its own arrangement). Responses use SessionMapping.Envelope, which adds the board document.
/// </summary>
public sealed record Session(string SessionId, string BoardId, object State, object Board)
{
    /// <summary>Alias required by API-CONTRACT.md (`id`); always equal to SessionId.</summary>
    [JsonPropertyName("id")]
    public string Id => SessionId;
}

/// <summary>Error body: { "code", "message", "requestId" }. Never contains a stack trace.</summary>
public sealed record ErrorBody(string Code, string Message, string RequestId);

/// <summary>Storage contract. Routes depend on this interface, never on a concrete store.</summary>
public interface ISessionStore
{
    Task<Session?> LoadAsync(string id);
    Task SaveAsync(Session session, bool failAfterWrite = false);
}

/// <summary>A controlled storage failure; the error middleware maps it to 500 SAVE_FAILED.</summary>
public sealed class SaveFailure(string message) : Exception(message)
{
    public SaveFailure() : this("Training failure injected after the write and before commit.") { }
}
