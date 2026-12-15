using Academy.Rules.Mansion;

namespace Academy.Api;

/// <summary>Where the hint should point (advice only; the legal moves come from the permitted list).</summary>
public sealed record HintTarget(int X, int Y, string Label);

/// <summary>
/// Everything the hint service receives. The C# server computes the legal directions; the hint service
/// never sees the board, walls or rules.
/// </summary>
public sealed record HintContext(IReadOnlyList<string> PermittedDirections, Position Position, HintTarget? Target, int StateVersion);

/// <summary>Outcome of one action. A rejection carries the unchanged state and an API error code.</summary>
public sealed record EngineResult(bool Accepted, string? Reason, object State);

/// <summary>
/// One playable board. Routes never touch board geometry or rule details; they ask the engine. Each session
/// owns its board: the board object is created for the session and stored with it, so the same session always
/// plays the same arrangement. The state object is the board's own record (MansionState for Haunted Mansion).
/// </summary>
public interface IBoardEngine
{
    string BoardId { get; }

    /// <summary>A new random board for a new game. When previous is given, the new layout differs from it.</summary>
    object NewBoard(Random random, object? previous);

    /// <summary>The approved fixed board. Used on request (layout "classic") and for rows stored before per-session boards.</summary>
    object ClassicBoard { get; }

    /// <summary>The board as the API sends it (camelCase document).</summary>
    object BoardDocument(object board);

    object BoardFromDocument(string json);
    object Start(object board);
    EngineResult Apply(object board, object state, MoveAction action);
    HintContext HintFor(object board, object state);
    object ParseState(string json);
}

/// <summary>
/// A stored session whose board this release no longer plays (for example a row written by the retired
/// 3x3 Treasure Hunt). The row is never read as another game and never changed; the API answers 410 BOARD_RETIRED.
/// </summary>
public sealed class RetiredBoardException(string boardId)
    : Exception($"Session uses board {boardId}, which this release no longer plays.")
{
    public string BoardId { get; } = boardId;
}

/// <summary>The Haunted Mansion board engine. Rules live only in MansionRules; geometry comes from the session's board.</summary>
public sealed class MansionEngine : IBoardEngine
{
    public string BoardId => Mansion5x5.Board.Id;

    public object NewBoard(Random random, object? previous) =>
        MansionBoardGenerator.Generate(random, previous as MansionBoard);

    public object ClassicBoard => Mansion5x5.Board;

    public object BoardDocument(object board) => MansionBoardDocument.FromBoard((MansionBoard)board);

    public object BoardFromDocument(string json) =>
        (System.Text.Json.JsonSerializer.Deserialize<MansionBoardDocument>(json, SessionMapping.Json)
            ?? throw new InvalidOperationException("Stored board is empty.")).ToBoard();

    public object Start(object board) => MansionRules.Initial((MansionBoard)board);

    public EngineResult Apply(object board, object state, MoveAction action)
    {
        var result = MansionRules.Evaluate((MansionBoard)board, (MansionState)state, action);
        return new EngineResult(result.Accepted, result.Reason, result.State);
    }

    public HintContext HintFor(object board, object state)
    {
        var b = (MansionBoard)board;
        var s = (MansionState)state;
        HintTarget? target = null;
        if (s.Status == "playing")
        {
            if (!s.HasKey)
            {
                target = new HintTarget(b.Key.X, b.Key.Y, "the key");
            }
            else
            {
                var clue = b.Clues.FirstOrDefault(c => !s.Collected.Contains(c.Id));
                target = clue is null
                    ? new HintTarget(b.Exit.X, b.Exit.Y, "the exit")
                    : new HintTarget(clue.X, clue.Y, "the next clue");
            }
        }
        return new HintContext(MansionRules.LegalDirections(b, s), s.Position, target,
            b.InitialMoves - s.MovesRemaining);
    }

    public object ParseState(string json)
    {
        var s = System.Text.Json.JsonSerializer.Deserialize<MansionState>(json, SessionMapping.Json)
            ?? throw new InvalidOperationException("Stored mansion state is empty.");
        // Missing lists on older rows read as empty lists, never null.
        return s with
        {
            Collected = s.Collected ?? Array.Empty<string>(),
            GhostsEncountered = s.GhostsEncountered ?? Array.Empty<string>(),
        };
    }
}

/// <summary>The boards this API serves. Haunted Mansion is the only game in this release.</summary>
public static class Boards
{
    private static readonly IBoardEngine[] All = { new MansionEngine() };

    public static IBoardEngine? Get(string id) => All.FirstOrDefault(e => e.BoardId == id);
}
