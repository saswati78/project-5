using Academy.Rules;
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
/// The state object is the board's own record (GameState for reference, MansionState for mansion).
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

/// <summary>The supplied treasure-hunt board. Its rules and API codes are unchanged from main.</summary>
public sealed class ReferenceEngine : IBoardEngine
{
    public string BoardId => ReferenceBoard.Id;

    public object BoardDocument() => ReferenceBoard.Value;

    public object Start() => Academy.Rules.Rules.InitialState(ReferenceBoard.Value);

    public EngineResult Apply(object state, MoveAction action)
    {
        var result = Academy.Rules.Rules.EvaluateMove(ReferenceBoard.Value, (GameState)state, action);
        // WALL and EDGE are both "a well-shaped action that is not allowed here".
        var reason = result.Reason switch
        {
            null => null,
            "WALL" or "EDGE" => "ILLEGAL_ACTION",
            "GAME_COMPLETE" => "GAME_COMPLETE",
            _ => "INVALID_REQUEST",
        };
        return new EngineResult(result.Accepted, reason, result.State);
    }

    public HintContext HintFor(object state)
    {
        var board = ReferenceBoard.Value;
        var s = (GameState)state;
        var permitted = Academy.Rules.Rules.Directions.Keys
            .Where(d => Academy.Rules.Rules.EvaluateMove(board, s, new MoveAction("move", d)).Accepted)
            .ToList();
        HintTarget? target = null;
        if (s.Status == "playing")
        {
            var next = board.Treasures.FirstOrDefault(t => !s.Collected.Contains(t.Id));
            target = next is null
                ? new HintTarget(board.Exit.X, board.Exit.Y, "the exit")
                : new HintTarget(next.X, next.Y, "the treasure");
        }
        return new HintContext(permitted, s.Position, target, board.InitialMoves - s.MovesRemaining);
    }

    public object ParseState(string json) =>
        System.Text.Json.JsonSerializer.Deserialize<GameState>(json, SessionMapping.Json)
        ?? throw new InvalidOperationException("Stored reference state is empty.");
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

/// <summary>The boards this API serves. Adding a board means adding one engine here.</summary>
public static class Boards
{
    private static readonly IBoardEngine[] All = { new ReferenceEngine(), new MansionEngine() };

    public static IBoardEngine? Get(string id) => All.FirstOrDefault(e => e.BoardId == id);
}
