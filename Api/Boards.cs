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
/// One playable board. Routes never touch board geometry or rule details; they ask the engine.
/// The state object is the board's own record (MansionState for the Haunted Mansion board).
/// </summary>
public interface IBoardEngine
{
    string BoardId { get; }
    object BoardDocument();
    object Start();
    EngineResult Apply(object state, MoveAction action);
    HintContext HintFor(object state);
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

/// <summary>The Haunted Mansion board (docs/API-CONTRACT-MANSION.md). Rules live only in MansionRules.</summary>
public sealed class MansionEngine : IBoardEngine
{
    private static readonly MansionBoard Board = Mansion5x5.Board;

    public string BoardId => Board.Id;

    public object BoardDocument() => new
    {
        id = Board.Id,
        name = Board.Name,
        width = Board.Width,
        height = Board.Height,
        start = new { x = Board.Start.X, y = Board.Start.Y },
        walls = Board.Walls.Select(w => new { x = w.X, y = w.Y }),
        clues = Board.Clues.Select(c => new { id = c.Id, x = c.X, y = c.Y, value = c.Value }),
        key = new { id = Board.Key.Id, x = Board.Key.X, y = Board.Key.Y, value = Board.Key.Value },
        doors = Board.Doors.Select(d => new { id = d.Id, x = d.X, y = d.Y }),
        ghosts = Board.Ghosts.Select(g => new
        {
            id = g.Id,
            x = g.X,
            y = g.Y,
            penalty = new { moves = g.PenaltyMoves, score = g.PenaltyScore },
        }),
        exit = new { x = Board.Exit.X, y = Board.Exit.Y },
        initialMoves = Board.InitialMoves,
        winBonusPerMove = Board.WinBonusPerMove,
    };

    public object Start() => MansionRules.Initial(Board);

    public EngineResult Apply(object state, MoveAction action)
    {
        var result = MansionRules.Evaluate(Board, (MansionState)state, action);
        return new EngineResult(result.Accepted, result.Reason, result.State);
    }

    public HintContext HintFor(object state)
    {
        var s = (MansionState)state;
        HintTarget? target = null;
        if (s.Status == "playing")
        {
            if (!s.HasKey)
            {
                target = new HintTarget(Board.Key.X, Board.Key.Y, "the key");
            }
            else
            {
                var clue = Board.Clues.FirstOrDefault(c => !s.Collected.Contains(c.Id));
                target = clue is null
                    ? new HintTarget(Board.Exit.X, Board.Exit.Y, "the exit")
                    : new HintTarget(clue.X, clue.Y, "the next clue");
            }
        }
        return new HintContext(MansionRules.LegalDirections(Board, s), s.Position, target,
            Board.InitialMoves - s.MovesRemaining);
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
