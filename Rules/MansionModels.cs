namespace Academy.Rules.Mansion;

// Haunted Mansion types (docs/API-CONTRACT-MANSION.md). Owned by the Mansion game: nothing here is shared
// with another game. JSON names are camelCase (set by the API), C# names are PascalCase.

/// <summary>A square on the board (x grows east, y grows south).</summary>
public sealed record Position(int X, int Y);

/// <summary>An action as received: both fields may be missing or wrong. Only "move" with a compass direction is valid.</summary>
public sealed record MoveAction(string? Type, string? Direction);

/// <summary>A collectable: a clue (worth points) or the key.</summary>
public sealed record Item(string Id, int X, int Y, int Value);

public sealed record Door(string Id, int X, int Y);

public sealed record Ghost(string Id, int X, int Y, int PenaltyMoves, int PenaltyScore);

public sealed record MansionBoard(
    string Id,
    string Name,
    int Width,
    int Height,
    Position Start,
    IReadOnlyList<Position> Walls,
    IReadOnlyList<Item> Clues,
    Item Key,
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
