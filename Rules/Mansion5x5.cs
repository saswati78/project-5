namespace Academy.Rules.Mansion;

/// <summary>The approved 5x5 Haunted Mansion board (PLANNING.md, decisions A-D).</summary>
public static class Mansion5x5
{
    public static readonly MansionBoard Board = new(
        Id: "mansion-5x5",
        Name: "Haunted Mansion Mystery",
        Width: 5,
        Height: 5,
        Start: new Position(0, 4),
        Walls: new[]
        {
            new Position(1, 1), new Position(2, 0), new Position(2, 1), new Position(2, 2),
            new Position(0, 3), new Position(3, 4), new Position(4, 1),
        },
        Clues: new[]
        {
            new Treasure("clue-1", 1, 0, 10),
            new Treasure("clue-2", 0, 2, 10),
            new Treasure("clue-3", 3, 3, 10),
        },
        Key: new Treasure("key", 2, 4, 5),
        Doors: new[] { new Door("door-1", 3, 0) },
        Ghosts: new[]
        {
            new Ghost("ghost-a", 2, 3, PenaltyMoves: 2, PenaltyScore: 5),
            new Ghost("ghost-b", 4, 2, PenaltyMoves: 2, PenaltyScore: 5),
        },
        Exit: new Position(4, 0),
        InitialMoves: 26,
        WinBonusPerMove: 1);
}
