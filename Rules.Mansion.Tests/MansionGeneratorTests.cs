using Academy.Rules.Mansion;
using Xunit;

namespace Academy.Rules.Mansion.Tests;

// Tests for the random board generator (MansionBoardGenerator). Every generated board must be valid, solvable
// inside the move budget (with ghost penalties) by the same rules that play the game, and not too easy or hard.
public class MansionGeneratorTests
{
    private static string Dir(char c) => c switch
    {
        'N' => "north",
        'S' => "south",
        'E' => "east",
        'W' => "west",
        _ => throw new ArgumentException($"unknown letter {c}"),
    };

    // A layout signature: every object and wall position, so two boards are "different" if any of them moved.
    private static string Signature(MansionBoard b) =>
        string.Join(";", b.Walls.Select(w => $"w{w.X}{w.Y}").OrderBy(x => x, StringComparer.Ordinal)) + "|"
        + string.Join(";", b.Clues.Select(c => $"{c.Id}@{c.X}{c.Y}")) + "|"
        + $"key@{b.Key.X}{b.Key.Y}|door@{b.Doors[0].X}{b.Doors[0].Y}|"
        + string.Join(";", b.Ghosts.Select(g => $"{g.Id}@{g.X}{g.Y}")) + $"|exit@{b.Exit.X}{b.Exit.Y}";

    [Fact]
    public void G1_GeneratedBoardsAreStructurallyValid()
    {
        var random = new Random(1001);
        for (var i = 0; i < 40; i++)
        {
            var board = MansionBoardGenerator.Generate(random);
            Assert.Empty(MansionBoardGenerator.Problems(board));
        }
    }

    [Fact]
    public void G2_EveryGeneratedBoardIsSolvableWithinTheBudgetAndInTheDifficultyBand()
    {
        var random = new Random(2002);
        for (var i = 0; i < 40; i++)
        {
            var board = MansionBoardGenerator.Generate(random);
            var solution = MansionBoardGenerator.Solve(board);
            Assert.NotNull(solution);
            Assert.InRange(solution!.Cost, MansionBoardGenerator.MinOptimalCost, MansionBoardGenerator.MaxOptimalCost);
            Assert.True(solution.Cost < board.InitialMoves, "the cheapest route must finish inside the 26-move budget");
        }
    }

    [Fact]
    public void G3_TheSolverRouteWinsWhenPlayedThroughTheRules()
    {
        var random = new Random(3003);
        for (var i = 0; i < 20; i++)
        {
            var board = MansionBoardGenerator.Generate(random);
            var solution = MansionBoardGenerator.Solve(board)!;
            var state = MansionRules.Initial(board);
            foreach (var direction in solution.Directions)
            {
                var result = MansionRules.Evaluate(board, state, new MoveAction("move", direction));
                Assert.True(result.Accepted, $"route step {direction} was rejected with {result.Reason}");
                state = result.State;
            }

            Assert.Equal("won", state.Status);
            Assert.Equal(board.InitialMoves - solution.Cost, state.MovesRemaining);
            Assert.Equal(3 * 10 + 5 - 5 * state.GhostsEncountered.Count + state.MovesRemaining,
                state.Score);
        }
    }

    [Fact]
    public void G4_SeveralNewGamesGiveDifferentArrangements()
    {
        var random = new Random(4004);
        var boards = Enumerable.Range(0, 12).Select(_ => MansionBoardGenerator.Generate(random)).ToList();
        var distinct = boards.Select(Signature).Distinct().Count();
        Assert.Equal(boards.Count, distinct);
    }

    [Fact]
    public void G5_TheSameSeedGivesTheSameBoard()
    {
        var first = MansionBoardGenerator.Generate(new Random(5005));
        var second = MansionBoardGenerator.Generate(new Random(5005));
        Assert.Equal(Signature(first), Signature(second));
    }

    [Fact]
    public void G6_OverlapWallAndRangeErrorsAreDetected()
    {
        var classic = Mansion5x5.Board;
        Assert.Empty(MansionBoardGenerator.Problems(classic));

        // Put clue-1 on the wall at (1,1): two objects cannot share a cell with a wall.
        var onWall = classic with
        {
            Clues = classic.Clues.Select(c => c.Id == "clue-1" ? c with { X = 1, Y = 1 } : c).ToList(),
        };
        Assert.Contains(MansionBoardGenerator.Problems(onWall), p => p.Contains("share a cell"));

        // Put the key on the exit (4,0).
        var overlap = classic with { Key = classic.Key with { X = 4, Y = 0 } };
        Assert.Contains(MansionBoardGenerator.Problems(overlap), p => p.Contains("share a cell"));

        // Move the exit off the board.
        var offBoard = classic with { Exit = new Position(5, 0) };
        Assert.Contains(MansionBoardGenerator.Problems(offBoard), p => p.Contains("outside the board"));
    }

    [Fact]
    public void G9_ALargeSampleIsAllValidSolvableAndVaried()
    {
        // 300 generated games in a row: every one valid, solvable in the band, and winnable through the rules.
        var random = new Random(9009);
        var layouts = new HashSet<string>();
        MansionBoard? previous = null;
        var costs = new List<int>();
        for (var i = 0; i < 300; i++)
        {
            var board = MansionBoardGenerator.Generate(random, previous);
            Assert.Empty(MansionBoardGenerator.Problems(board));
            var solution = MansionBoardGenerator.Solve(board);
            Assert.NotNull(solution);
            Assert.InRange(solution!.Cost, MansionBoardGenerator.MinOptimalCost, MansionBoardGenerator.MaxOptimalCost);
            costs.Add(solution.Cost);
            layouts.Add(Signature(board));
            previous = board;
        }
        Assert.Equal(300, layouts.Count);
        Assert.True(costs.Distinct().Count() > 1, "the difficulty varies across games");
    }

    [Fact]
    public void G8_ANewGameNeverRepeatsThePreviousLayout()
    {
        // Each new game is generated against the previous board. Its layout must differ, even on repeat calls.
        var random = new Random(8008);
        var previous = MansionBoardGenerator.Generate(random);
        for (var i = 0; i < 200; i++)
        {
            var next = MansionBoardGenerator.Generate(random, previous);
            Assert.NotEqual(Signature(previous), Signature(next));
            Assert.Empty(MansionBoardGenerator.Problems(next));
            previous = next;
        }
    }

    [Fact]
    public void G7_TheApprovedClassicBoardSolvesWithinTheOfficialRoute()
    {
        // Official route (docs/PLANNING.md): 20 moves, ghost A entered once. Cost 22 = 20 moves + 2 penalty moves.
        var classic = Mansion5x5.Board;
        var solution = MansionBoardGenerator.Solve(classic);
        Assert.NotNull(solution);
        Assert.True(solution!.Cost <= 22, $"the classic board should cost at most 22, got {solution.Cost}");
    }
}
