namespace Academy.Rules.Mansion;

/// <summary>
/// Haunted Mansion rules. Pure functions: they never mutate their inputs. The C# server is the single source
/// of truth for permitted moves (decision C); the hint service only chooses from LegalDirections.
/// </summary>
public static class MansionRules
{
    /// <summary>The compass moves this game accepts, in N, E, S, W order (the hint service keeps the same order).</summary>
    public static readonly IReadOnlyDictionary<string, (int Dx, int Dy)> Directions =
        new Dictionary<string, (int, int)>
        {
            ["north"] = (0, -1),
            ["east"] = (1, 0),
            ["south"] = (0, 1),
            ["west"] = (-1, 0),
        };

    public static MansionState Initial(MansionBoard board) =>
        new(board.Start, board.InitialMoves, 0, Array.Empty<string>(), "playing",
            HasKey: false, DoorOpen: false, GhostsEncountered: Array.Empty<string>());

    /// <summary>Checks in this order: game over, action shape, board edge or wall, locked door, locked exit.</summary>
    public static MansionResult Evaluate(MansionBoard board, MansionState state, MoveAction? action)
    {
        if (state.Status != "playing") return Reject(state, "GAME_COMPLETE");
        if (action is null || action.Type != "move" || action.Direction is null
            || !Directions.TryGetValue(action.Direction, out var step))
        {
            return Reject(state, "INVALID_REQUEST");
        }

        var x = state.Position.X + step.Dx;
        var y = state.Position.Y + step.Dy;
        if (x < 0 || y < 0 || x >= board.Width || y >= board.Height) return Reject(state, "ILLEGAL_ACTION");
        if (board.Walls.Any(w => w.X == x && w.Y == y)) return Reject(state, "ILLEGAL_ACTION");

        var isDoor = board.Doors.Any(d => d.X == x && d.Y == y);
        if (isDoor && !state.HasKey) return Reject(state, "DOOR_LOCKED");

        var isExit = x == board.Exit.X && y == board.Exit.Y;
        var allClues = board.Clues.All(c => state.Collected.Contains(c.Id));
        if (isExit && !(allClues && state.HasKey)) return Reject(state, "EXIT_LOCKED");

        // The move is accepted. Every step costs one move; a first ghost encounter adds its penalty.
        var collected = state.Collected.ToList();
        var ghosts = state.GhostsEncountered.ToList();
        var hasKey = state.HasKey;
        var score = state.Score;
        var cost = 1;

        foreach (var clue in board.Clues)
        {
            if (clue.X == x && clue.Y == y && !collected.Contains(clue.Id))
            {
                collected.Add(clue.Id);
                score += clue.Value;
            }
        }

        if (board.Key.X == x && board.Key.Y == y && !hasKey)
        {
            hasKey = true;
            collected.Add(board.Key.Id);
            score += board.Key.Value;
        }

        foreach (var ghost in board.Ghosts)
        {
            if (ghost.X == x && ghost.Y == y && !ghosts.Contains(ghost.Id))
            {
                ghosts.Add(ghost.Id);
                cost += ghost.PenaltyMoves;
                score -= ghost.PenaltyScore;
            }
        }

        // Approved edge case: the penalty applies even when it exhausts the budget. Moves never go below zero.
        var moves = Math.Max(0, state.MovesRemaining - cost);
        var doorOpen = state.DoorOpen || isDoor;

        string status;
        if (isExit)
        {
            status = "won";
            score += moves * board.WinBonusPerMove;
        }
        else
        {
            status = moves == 0 ? "lost" : "playing";
        }

        var next = new MansionState(new Position(x, y), moves, score, collected, status, hasKey, doorOpen, ghosts);
        return new MansionResult(true, null, next);
    }

    /// <summary>Directions that Evaluate would accept from this state. The hint service may only choose from these.</summary>
    public static IReadOnlyList<string> LegalDirections(MansionBoard board, MansionState state) =>
        Directions.Keys
            .Where(d => Evaluate(board, state, new MoveAction("move", d)).Accepted)
            .ToList();

    private static MansionResult Reject(MansionState state, string reason) => new(false, reason, state);
}
