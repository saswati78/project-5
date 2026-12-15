namespace Academy.Rules.Mansion;

/// <summary>
/// Makes a new random 5x5 board for each new game. The start (0,4), the clues, key, ghosts, door, exit and
/// walls are placed at random, then the board is accepted only if the rules engine can solve it inside the
/// move budget, and not too easily or too hard. The solver uses MansionRules.Evaluate, so it applies the
/// same rules that play the game (the rules stay the single source of truth).
/// </summary>
public static class MansionBoardGenerator
{
    /// <summary>Cheapest winning route (moves plus ghost penalties) must be at least this many moves.</summary>
    public const int MinOptimalCost = 14;

    /// <summary>Cheapest winning route must be at most this many moves: at least 4 moves to spare.</summary>
    public const int MaxOptimalCost = 22;

    public const int MinWalls = 5;
    public const int MaxWalls = 8;

    private const int Size = 5;
    private const int MaxAttempts = 5000;
    private static readonly Position StartCell = new(0, 4);

    /// <summary>The optimal route found by the solver: total cost and the directions, in order.</summary>
    public sealed record Solution(int Cost, IReadOnlyList<string> Directions);

    /// <summary>
    /// Returns a board that passes every structural check and is solvable within the difficulty band. When
    /// <paramref name="previous"/> is given, the result never has the same layout as it (a new game is never a repeat).
    /// </summary>
    public static MansionBoard Generate(Random random, MansionBoard? previous = null)
    {
        for (var attempt = 0; attempt < MaxAttempts; attempt++)
        {
            var candidate = Candidate(random);
            if (previous is not null && Layout(candidate) == Layout(previous)) continue;
            var solution = Solve(candidate);
            if (solution is null) continue;
            if (solution.Cost < MinOptimalCost || solution.Cost > MaxOptimalCost) continue;
            if (Problems(candidate).Count != 0) continue;
            return candidate;
        }

        throw new InvalidOperationException("No playable Haunted Mansion board was found. This should not happen.");
    }

    /// <summary>
    /// A signature of the arrangement: every wall and object position. Two boards with the same signature
    /// are the same layout, so a new game must not reuse it.
    /// </summary>
    public static string Layout(MansionBoard b) =>
        string.Join(";", b.Walls.Select(w => $"w{w.X}{w.Y}").OrderBy(x => x, StringComparer.Ordinal)) + "|"
        + string.Join(";", b.Clues.Select(c => $"{c.Id}@{c.X}{c.Y}")) + "|"
        + $"key@{b.Key.X}{b.Key.Y}|door@{b.Doors[0].X}{b.Doors[0].Y}|"
        + string.Join(";", b.Ghosts.Select(g => $"{g.Id}@{g.X}{g.Y}")) + $"|exit@{b.Exit.X}{b.Exit.Y}";

    /// <summary>One random arrangement. It may be unsolvable or too easy or hard; Generate filters those out.</summary>
    public static MansionBoard Candidate(Random random)
    {
        var cells = new List<Position>();
        for (var y = 0; y < Size; y++)
        {
            for (var x = 0; x < Size; x++)
            {
                if (!(x == StartCell.X && y == StartCell.Y)) cells.Add(new Position(x, y));
            }
        }
        Shuffle(cells, random);

        var wallCount = random.Next(MinWalls, MaxWalls + 1);
        var walls = cells.Take(wallCount).ToList();
        // Eight object cells come next: three clues, the key, the locked door, two ghosts and the exit.
        var objects = cells.Skip(wallCount).Take(8).ToList();

        var clues = new List<Item>
        {
            new("clue-1", objects[0].X, objects[0].Y, 10),
            new("clue-2", objects[1].X, objects[1].Y, 10),
            new("clue-3", objects[2].X, objects[2].Y, 10),
        };
        var key = new Item("key", objects[3].X, objects[3].Y, 5);
        var door = new Door("door-1", objects[4].X, objects[4].Y);
        var ghosts = new List<Ghost>
        {
            new("ghost-a", objects[5].X, objects[5].Y, PenaltyMoves: 2, PenaltyScore: 5),
            new("ghost-b", objects[6].X, objects[6].Y, PenaltyMoves: 2, PenaltyScore: 5),
        };
        var exit = objects[7];

        return new MansionBoard(
            Id: "mansion-5x5",
            Name: "Haunted Mansion Mystery",
            Width: Size,
            Height: Size,
            Start: StartCell,
            Walls: walls,
            Clues: clues,
            Key: key,
            Doors: new[] { door },
            Ghosts: ghosts,
            Exit: exit,
            InitialMoves: 26,
            WinBonusPerMove: 1);
    }

    /// <summary>
    /// Structural checks: size, start, bounds, no two objects or walls on one cell, counts of each kind,
    /// and the fixed values of the approved game. An empty list means the board is structurally valid.
    /// </summary>
    public static IReadOnlyList<string> Problems(MansionBoard board)
    {
        var problems = new List<string>();
        if (board.Width != Size || board.Height != Size) problems.Add("board is not 5 by 5");
        if (board.Start != StartCell) problems.Add("start is not (0,4)");
        if (board.Walls.Count is < MinWalls or > MaxWalls) problems.Add("wall count is outside 5-8");
        if (board.Clues.Count != 3) problems.Add("there must be exactly three clues");
        if (board.Clues.Any(c => c.Value != 10)) problems.Add("each clue must be worth 10");
        if (board.Key.Value != 5) problems.Add("the key must be worth 5");
        if (board.Doors.Count != 1) problems.Add("there must be exactly one locked door");
        if (board.Ghosts.Count != 2) problems.Add("there must be exactly two ghosts");
        if (board.Ghosts.Any(g => g.PenaltyMoves != 2 || g.PenaltyScore != 5))
            problems.Add("each ghost costs 2 moves and 5 score");
        if (board.InitialMoves != 26) problems.Add("the move budget must be 26");
        if (board.WinBonusPerMove != 1) problems.Add("the win bonus must be 1 point per move");

        var occupied = new List<Position> { board.Start };
        occupied.AddRange(board.Walls);
        occupied.AddRange(board.Clues.Select(c => new Position(c.X, c.Y)));
        occupied.Add(new Position(board.Key.X, board.Key.Y));
        occupied.AddRange(board.Doors.Select(d => new Position(d.X, d.Y)));
        occupied.AddRange(board.Ghosts.Select(g => new Position(g.X, g.Y)));
        occupied.Add(board.Exit);

        if (occupied.Any(p => p.X < 0 || p.Y < 0 || p.X >= Size || p.Y >= Size))
            problems.Add("an object or wall is outside the board");
        if (occupied.Distinct().Count() != occupied.Count)
            problems.Add("two objects, walls or the start share a cell");

        return problems;
    }

    /// <summary>
    /// Cheapest winning route, found by Dijkstra over the rules' own states. Cost is moves used plus ghost
    /// penalties (26 - moves remaining). Returns null when no route wins within the move budget.
    /// </summary>
    public static Solution? Solve(MansionBoard board)
    {
        var start = MansionRules.Initial(board);
        var startKey = KeyOf(start);
        var nodes = new Dictionary<string, Node> { [startKey] = new(start, 0, null, null) };
        var queue = new PriorityQueue<string, int>();
        queue.Enqueue(startKey, 0);

        while (queue.TryDequeue(out var key, out var cost))
        {
            var node = nodes[key];
            if (node.Cost != cost) continue; // a cheaper route to this state was found later

            if (node.State.Status == "won") return new Solution(cost, Route(nodes, key));

            foreach (var direction in MansionRules.Directions.Keys)
            {
                var result = MansionRules.Evaluate(board, node.State, new MoveAction("move", direction));
                if (!result.Accepted || result.State.Status == "lost") continue;

                var next = result.State;
                var nextCost = board.InitialMoves - next.MovesRemaining;
                var nextKey = KeyOf(next);
                if (nodes.TryGetValue(nextKey, out var known) && known.Cost <= nextCost) continue;

                nodes[nextKey] = new Node(next, nextCost, key, direction);
                queue.Enqueue(nextKey, nextCost);
            }
        }

        return null;
    }

    /// <summary>Two states are the same when position, key, door, collected items and ghosts match.</summary>
    private static string KeyOf(MansionState s) =>
        $"{s.Position.X},{s.Position.Y}|{s.HasKey}|{s.DoorOpen}|"
        + string.Join(",", s.Collected.OrderBy(x => x, StringComparer.Ordinal)) + "|"
        + string.Join(",", s.GhostsEncountered.OrderBy(x => x, StringComparer.Ordinal));

    private static IReadOnlyList<string> Route(Dictionary<string, Node> nodes, string key)
    {
        var directions = new List<string>();
        for (var current = key; nodes[current].Direction is { } direction; current = nodes[current].PreviousKey!)
        {
            directions.Add(direction);
        }
        directions.Reverse();
        return directions;
    }

    private static void Shuffle<T>(IList<T> items, Random random)
    {
        for (var i = items.Count - 1; i > 0; i--)
        {
            var j = random.Next(i + 1);
            (items[i], items[j]) = (items[j], items[i]);
        }
    }

    private sealed record Node(MansionState State, int Cost, string? PreviousKey, string? Direction);
}
