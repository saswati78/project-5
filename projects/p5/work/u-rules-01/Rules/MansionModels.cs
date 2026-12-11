namespace Academy.Rules.Mansion;

// Haunted Mansion types (docs/API-CONTRACT-MANSION.md). The treasure-hunt types in Models.cs are unchanged.
// Position, Treasure and MoveAction are shared with the reference board.

public sealed record Door(string Id, int X, int Y);

public sealed record Ghost(string Id, int X, int Y, int PenaltyMoves, int PenaltyScore);

public sealed record MansionBoard(
    string Id,
    string Name,
    int Width,
    int Height,
    Position Start,
    IReadOnlyList<Position> Walls,
    IReadOnlyList<Treasure> Clues,
    Treasure Key,
    IReadOnlyList<Door> Doors,
    IReadOnlyList<Ghost> Ghosts,
    Position Exit,
    int InitialMoves,
    int WinBonusPerMove);

public sealed record MansionState(
    Position Position,
    int MovesRemaining,
    int Score,
    IReadOnlyList<string> Collected,
    string Status,
    bool HasKey,
    bool DoorOpen,
    IReadOnlyList<string> GhostsEncountered);

/// <summary>Result of one mansion action. A rejection returns the same state instance, unchanged.</summary>
public sealed record MansionResult(bool Accepted, string? Reason, MansionState State);
