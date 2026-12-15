using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace Academy.Api;

/// <summary>One row of the Sessions table. StateJson holds the whole GameState as JSON text.</summary>
public sealed class SessionRow
{
    public string SessionId { get; set; } = "";
    public string BoardId { get; set; } = "";
    public string StateJson { get; set; } = "";
}

/// <summary>
/// Supplied EF Core context (scoped: one per request). The schema decisions below are fixed and
/// match the InitialSessions migration; do not change them in the sessions.
/// </summary>
public sealed class GameDb(DbContextOptions<GameDb> options) : DbContext(options)
{
    public DbSet<SessionRow> Sessions => Set<SessionRow>();

    protected override void OnModelCreating(ModelBuilder model)
    {
        model.Entity<SessionRow>(row =>
        {
            row.ToTable("Sessions");
            row.HasKey(s => s.SessionId);
            row.Property(s => s.BoardId).IsRequired();
            row.Property(s => s.StateJson).IsRequired();
        });
    }
}

/// <summary>Lets the EF tools build the context at design time (used to author the migration).</summary>
public sealed class GameDbDesignTimeFactory : IDesignTimeDbContextFactory<GameDb>
{
    public GameDb CreateDbContext(string[] args) =>
        new(new DbContextOptionsBuilder<GameDb>().UseSqlite("Data Source=design-time.db").Options);
}

/// <summary>Converts between the API envelope and the stored row.</summary>
public static class SessionMapping
{
    /// <summary>Web defaults: camelCase names, so every GameState field round-trips.</summary>
    public static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);

    /// <summary>
    /// StateJson holds { "board": <board document>, "state": <state> }. Rows written before per-session boards
    /// hold the bare state only; they are read as the classic board, unchanged.
    /// </summary>
    public static SessionRow ToRow(Session session)
    {
        var engine = Boards.Get(session.BoardId) ?? throw new RetiredBoardException(session.BoardId);
        return new SessionRow
        {
            SessionId = session.SessionId,
            BoardId = session.BoardId,
            StateJson = JsonSerializer.Serialize(new
            {
                board = engine.BoardDocument(session.Board),
                state = session.State,
            }, Json),
        };
    }

    /// <summary>The board decides the state type. Only mansion-5x5 rows are played; any other board is retired.</summary>
    public static Session FromRow(SessionRow row)
    {
        var engine = Boards.Get(row.BoardId) ?? throw new RetiredBoardException(row.BoardId);
        using var document = JsonDocument.Parse(row.StateJson);
        var root = document.RootElement;
        if (root.ValueKind == JsonValueKind.Object && root.TryGetProperty("board", out var board)
            && root.TryGetProperty("state", out var state))
        {
            return new Session(row.SessionId, row.BoardId, engine.ParseState(state.GetRawText()),
                engine.BoardFromDocument(board.GetRawText()));
        }

        return new Session(row.SessionId, row.BoardId, engine.ParseState(row.StateJson), engine.ClassicBoard);
    }

    /// <summary>The response envelope: sessionId, boardId, state, id (same as sessionId) and the session's board.</summary>
    public static object Envelope(Session session)
    {
        var engine = Boards.Get(session.BoardId) ?? throw new RetiredBoardException(session.BoardId);
        return new
        {
            sessionId = session.SessionId,
            boardId = session.BoardId,
            state = session.State,
            id = session.SessionId,
            board = engine.BoardDocument(session.Board),
        };
    }
}
