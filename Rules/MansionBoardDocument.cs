namespace Academy.Rules.Mansion;

/// <summary>
/// The board as the API sends it to the page and stores it with each session (camelCase JSON, as in
/// docs/API-CONTRACT-MANSION.md). Ghost penalties are nested under "penalty", as the API has always sent them.
/// </summary>
public sealed record MansionBoardDocument(
    string Id,
    string Name,
    int Width,
    int Height,
    Position Start,
    IReadOnlyList<Position> Walls,
    IReadOnlyList<Item> Clues,
    Item Key,
    IReadOnlyList<Door> Doors,
    IReadOnlyList<GhostDocument> Ghosts,
    Position Exit,
    int InitialMoves,
    int WinBonusPerMove)
{
    public static MansionBoardDocument FromBoard(MansionBoard board) => new(
        board.Id, board.Name, board.Width, board.Height, board.Start, board.Walls, board.Clues, board.Key,
        board.Doors,
        board.Ghosts.Select(g => new GhostDocument(g.Id, g.X, g.Y, new GhostPenalty(g.PenaltyMoves, g.PenaltyScore))).ToList(),
        board.Exit, board.InitialMoves, board.WinBonusPerMove);

    public MansionBoard ToBoard() => new(
        Id, Name, Width, Height, Start, Walls, Clues, Key, Doors,
        Ghosts.Select(g => new Ghost(g.Id, g.X, g.Y, g.Penalty.Moves, g.Penalty.Score)).ToList(),
        Exit, InitialMoves, WinBonusPerMove);
}

public sealed record GhostDocument(string Id, int X, int Y, GhostPenalty Penalty);

public sealed record GhostPenalty(int Moves, int Score);
