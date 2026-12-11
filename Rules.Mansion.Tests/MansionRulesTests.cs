using Academy.Rules;
using Academy.Rules.Mansion;
using Xunit;

namespace Academy.Rules.Mansion.Tests;

// Phase 3 tests for the Haunted Mansion rules, written BEFORE the implementation (TEST-PLAN-MANSION.md §1).
// They reference the planned API: MansionBoard, MansionState, MansionResult, MansionRules, Mansion5x5.
// Expected failure before implementation: compile errors, because those types do not exist yet.
//
// Move letters: N, S, E, W. Each test starts from the board's initial state unless it builds a state directly.
public class MansionRulesTests
{
    private static readonly MansionBoard Board = Mansion5x5.Board;

    // Board with the wall at (4,1) removed. Used only by U11 to prove the key rule lives in the rules.
    private static readonly MansionBoard BoardWithoutWall41 = Board with
    {
        Walls = Board.Walls.Where(w => !(w.X == 4 && w.Y == 1)).ToList(),
    };

    private static string Dir(char c) => c switch
    {
        'N' => "north",
        'S' => "south",
        'E' => "east",
        'W' => "west",
        _ => throw new ArgumentException($"unknown letter {c}"),
    };

    private static MoveAction Act(char c) => new("move", Dir(c));

    private static MansionResult Step(MansionBoard board, MansionState state, char c) =>
        MansionRules.Evaluate(board, state, Act(c));

    // Plays a sequence such as "E E W N" from the given state. Every step must be accepted.
    private static MansionState Walk(MansionBoard board, MansionState state, string letters)
    {
        foreach (var c in letters.Replace(" ", ""))
        {
            var result = Step(board, state, c);
            Assert.True(result.Accepted, $"step {c} was rejected with {result.Reason}");
            state = result.State;
        }
        return state;
    }

    private static MansionState Start() => MansionRules.Initial(Board);

    [Fact]
    public void U1_InitialStateOfMansion()
    {
        var s = Start();
        Assert.Equal(new Position(0, 4), s.Position);
        Assert.Equal(26, s.MovesRemaining);
        Assert.Equal(0, s.Score);
        Assert.Equal("playing", s.Status);
        Assert.False(s.HasKey);
        Assert.False(s.DoorOpen);
        Assert.Empty(s.Collected);
        Assert.Empty(s.GhostsEncountered);
    }

    [Fact]
    public void U2_BoardCountsMatchTheContract()
    {
        Assert.Equal("mansion-5x5", Board.Id);
        Assert.Equal(5, Board.Width);
        Assert.Equal(5, Board.Height);
        Assert.Equal(7, Board.Walls.Count);
        Assert.Equal(3, Board.Clues.Count);
        Assert.Equal("key", Board.Key.Id);
        Assert.Equal(2, Board.Ghosts.Count);
        Assert.Single(Board.Doors);
        Assert.Equal(new Position(4, 0), Board.Exit);
    }

    [Fact]
    public void U3_MoveIntoOpenCellChargesOneMove()
    {
        var result = Step(Board, Start(), 'E');
        Assert.True(result.Accepted);
        Assert.Equal(new Position(1, 4), result.State.Position);
        Assert.Equal(25, result.State.MovesRemaining);
        Assert.Empty(result.State.Collected);
    }

    [Fact]
    public void U4_MoveOffBoardIsRejectedWithoutCharge()
    {
        var start = Start();
        var result = Step(Board, start, 'S'); // row 5 does not exist
        Assert.False(result.Accepted);
        Assert.Equal("ILLEGAL_ACTION", result.Reason);
        Assert.Equal(start, result.State);
    }

    [Fact]
    public void U5_MoveIntoWallIsRejectedWithoutCharge()
    {
        var before = Walk(Board, Start(), "E N N"); // now at (1,2); (1,1) is a wall
        var result = Step(Board, before, 'N');
        Assert.False(result.Accepted);
        Assert.Equal("ILLEGAL_ACTION", result.Reason);
        Assert.Equal(before, result.State);
    }

    [Fact]
    public void U6_DoorWithoutKeyIsRejectedWithoutCharge()
    {
        // Route to (3,1) without the key, then into the locked door at (3,0).
        var before = Walk(Board, Start(), "E N E E N N");
        Assert.Equal(new Position(3, 1), before.Position);
        var result = Step(Board, before, 'N');
        Assert.False(result.Accepted);
        Assert.Equal("DOOR_LOCKED", result.Reason);
        Assert.Equal(before, result.State);
    }

    [Fact]
    public void U7_KeyIsCollectedOnceForFiveAndSetsHasKey()
    {
        var afterKey = Walk(Board, Start(), "E E");
        Assert.True(afterKey.HasKey);
        Assert.Equal(5, afterKey.Score);
        Assert.Equal(new[] { "key" }, afterKey.Collected);
        Assert.Equal(24, afterKey.MovesRemaining);

        // Leave and re-enter the key cell: no second pickup.
        var again = Walk(Board, afterKey, "W E");
        Assert.Equal(5, again.Score);
        Assert.Single(again.Collected);
    }

    [Fact]
    public void U8_MoveIntoDoorWithKeyOpensItAndChargesOneMove()
    {
        // Key collected, then through Ghost A to (3,1); the door step is the last one.
        var before = Walk(Board, Start(), "E E W N E E N N");
        Assert.True(before.HasKey);
        Assert.Equal(new Position(3, 1), before.Position);
        Assert.False(before.DoorOpen);

        var result = Step(Board, before, 'N');
        Assert.True(result.Accepted);
        Assert.Equal(new Position(3, 0), result.State.Position);
        Assert.True(result.State.DoorOpen);
        Assert.Equal(before.MovesRemaining - 1, result.State.MovesRemaining);
    }

    [Fact]
    public void U9_EachClueScoresTenOnceAndRevisitingGivesNothing()
    {
        // clue-2 at (0,2)
        var atClue2 = Walk(Board, Start(), "E N N W");
        Assert.Equal(10, atClue2.Score);
        Assert.Contains("clue-2", atClue2.Collected);

        var revisit = Walk(Board, atClue2, "E W");
        Assert.Equal(10, revisit.Score);
        Assert.Single(revisit.Collected);

        // clue-1 at (1,0)
        var atClue1 = Walk(Board, revisit, "N N E");
        Assert.Equal(20, atClue1.Score);
        Assert.Contains("clue-1", atClue1.Collected);
    }

    [Fact]
    public void U10_ExitWithFewerThanThreeCluesIsRejectedWithoutCharge()
    {
        // Key collected, through Ghost A, clue-3 collected, through the door. Clue-1 and clue-2 missing.
        var before = Walk(Board, Start(), "E E W N E E N N N");
        Assert.True(before.DoorOpen);
        Assert.Equal(new Position(3, 0), before.Position);

        var result = Step(Board, before, 'E'); // (4,0) is the exit
        Assert.False(result.Accepted);
        Assert.Equal("EXIT_LOCKED", result.Reason);
        Assert.Equal(before, result.State);
        Assert.NotEqual("won", result.State.Status);
    }

    [Fact]
    public void U11_ExitWithAllCluesButNoKeyIsRejected()
    {
        // Artificial board without the (4,1) wall: the exit is reachable without the key.
        // Route collects all three clues and both ghosts, never the key.
        var before = Walk(BoardWithoutWall41, Start(), "E N N W N N E W S S E S E E E N N");
        Assert.Equal(new Position(4, 1), before.Position);
        Assert.False(before.HasKey);
        Assert.Equal(3, before.Collected.Count(id => id.StartsWith("clue-")));

        var result = Step(BoardWithoutWall41, before, 'N');
        Assert.False(result.Accepted);
        Assert.Equal("EXIT_LOCKED", result.Reason);
        Assert.NotEqual("won", result.State.Status);
        Assert.Equal(before, result.State);
    }

    [Fact]
    public void U12_WinOnExitWithThreeCluesAndKeyAddsBonusPerRemainingMove()
    {
        var won = Walk(Board, Start(), "E E W N N W N N E W S S E S E E N N N E");
        Assert.Equal("won", won.Status);
        var clueAndKeyPoints = 10 * 3 + 5;
        var ghostPenalties = 5 * won.GhostsEncountered.Count;
        Assert.Equal(clueAndKeyPoints - ghostPenalties + won.MovesRemaining, won.Score);
    }

    [Fact]
    public void U13_BudgetReachingZeroWithoutWinIsLost()
    {
        var almostOut = new MansionState(
            new Position(1, 4), 1, 0, Array.Empty<string>(), "playing",
            HasKey: false, DoorOpen: false, GhostsEncountered: Array.Empty<string>());
        var result = Step(Board, almostOut, 'N'); // (1,3) is an open cell
        Assert.True(result.Accepted);
        Assert.Equal(0, result.State.MovesRemaining);
        Assert.Equal("lost", result.State.Status);
    }

    [Fact]
    public void U14_AnyActionAfterWinOrLossIsRejectedAsGameComplete()
    {
        var won = Walk(Board, Start(), "E E W N N W N N E W S S E S E E N N N E");
        var afterWin = Step(Board, won, 'W');
        Assert.False(afterWin.Accepted);
        Assert.Equal("GAME_COMPLETE", afterWin.Reason);
        Assert.Equal(won, afterWin.State);

        var lost = new MansionState(
            new Position(1, 3), 0, 0, Array.Empty<string>(), "lost",
            HasKey: false, DoorOpen: false, GhostsEncountered: Array.Empty<string>());
        var afterLoss = Step(Board, lost, 'N');
        Assert.False(afterLoss.Accepted);
        Assert.Equal("GAME_COMPLETE", afterLoss.Reason);
        Assert.Equal(lost, afterLoss.State);
    }

    [Fact]
    public void U15_GhostAFirstEncounterCostsTwoExtraMovesAndFiveScore()
    {
        var atGhostEdge = Walk(Board, Start(), "E N"); // (1,3), 24 moves left
        var result = Step(Board, atGhostEdge, 'E'); // (2,3) is Ghost A
        Assert.True(result.Accepted);
        Assert.Equal(atGhostEdge.MovesRemaining - 3, result.State.MovesRemaining);
        Assert.Equal(atGhostEdge.Score - 5, result.State.Score);
        Assert.Equal(new[] { "ghost-a" }, result.State.GhostsEncountered);
    }

    [Fact]
    public void U16_GhostARevisitCostsOneMoveAndNoPenalty()
    {
        var afterFirst = Walk(Board, Start(), "E N E"); // first encounter
        var back = Walk(Board, afterFirst, "W");
        var revisit = Step(Board, back, 'E');
        Assert.True(revisit.Accepted);
        Assert.Equal(back.MovesRemaining - 1, revisit.State.MovesRemaining);
        Assert.Equal(afterFirst.Score, revisit.State.Score);
        Assert.Equal(new[] { "ghost-a" }, revisit.State.GhostsEncountered);
    }

    [Fact]
    public void U17_GhostBFirstEncounterCostsTwoExtraMovesAndFiveScore()
    {
        // Route: E N E(Ghost A) E(clue-3) E N(Ghost B). The last step is the Ghost B encounter.
        var beforeB = Walk(Board, Start(), "E N E E E");
        var result = Step(Board, beforeB, 'N');
        Assert.True(result.Accepted);
        Assert.Equal(new Position(4, 2), result.State.Position);
        Assert.Equal(beforeB.MovesRemaining - 3, result.State.MovesRemaining);
        Assert.Equal(beforeB.Score - 5, result.State.Score);
        Assert.Contains("ghost-b", result.State.GhostsEncountered);
    }

    [Fact]
    public void U18_GhostBRevisitCostsOneMoveAndNoPenalty()
    {
        var atB = Walk(Board, Start(), "E N E E E N");
        var away = Walk(Board, atB, "S");
        var revisit = Step(Board, away, 'N');
        Assert.True(revisit.Accepted);
        Assert.Equal(away.MovesRemaining - 1, revisit.State.MovesRemaining);
        Assert.Equal(atB.Score, revisit.State.Score);
        Assert.Equal(1, revisit.State.GhostsEncountered.Count(id => id == "ghost-b"));
    }

    [Fact]
    public void U19_GhostPenaltyDoesNotSetLostWhileMovesRemain()
    {
        // Four moves left at (1,3). Ghost A costs 1 + 2 = 3, which leaves one move.
        var state = new MansionState(
            new Position(1, 3), 4, 0, Array.Empty<string>(), "playing",
            HasKey: false, DoorOpen: false, GhostsEncountered: Array.Empty<string>());
        var result = Step(Board, state, 'E');
        Assert.True(result.Accepted);
        Assert.Equal(1, result.State.MovesRemaining);
        Assert.Equal("playing", result.State.Status);
    }

    [Fact]
    public void U20_WinningRouteWithoutGhostBKeepsGhostBUntouched()
    {
        var won = Walk(Board, Start(), "E E W N N W N N E W S S E S E E N N N E");
        Assert.Equal("won", won.Status);
        Assert.Equal(new[] { "ghost-a" }, won.GhostsEncountered);
        Assert.DoesNotContain("ghost-b", won.GhostsEncountered);
    }

    [Fact]
    public void U21_EachGhostPenaltyAppliesOnceWhenBothAreEncountered()
    {
        // E N E(Ghost A) E(clue-3) E N(Ghost B): 6 actions + 2 + 2 penalty moves = 16 left.
        // Score: clue-3 +10, minus 5 per ghost = 0.
        var state = Walk(Board, Start(), "E N E E E N");
        Assert.Equal(new[] { "ghost-a", "ghost-b" }, state.GhostsEncountered.OrderBy(x => x));
        Assert.Equal(26 - 6 - 4, state.MovesRemaining);
        Assert.Equal(10 - 5 - 5, state.Score);
    }

    [Fact]
    public void U22_OfficialWinningRouteEndsWithTheExpectedFullState()
    {
        var won = Walk(Board, Start(), "E E W N N W N N E W S S E S E E N N N E");
        Assert.Equal(new Position(4, 0), won.Position);
        Assert.Equal(4, won.MovesRemaining);
        Assert.Equal(34, won.Score);
        Assert.Equal("won", won.Status);
        Assert.True(won.HasKey);
        Assert.True(won.DoorOpen);
        Assert.Equal(new[] { "ghost-a" }, won.GhostsEncountered);
        Assert.Equal(
            new[] { "clue-1", "clue-2", "clue-3", "key" }.OrderBy(x => x),
            won.Collected.OrderBy(x => x));
    }

    [Fact]
    public void U23_GhostAPenaltyAppliesOnceAcrossRepeatedVisits()
    {
        var state = Walk(Board, Start(), "E N E W E W E");
        // E(1) N(1) E into Ghost A(3) W(1) E revisit(1) W(1) E revisit(1) = 9 moves, so 17 left.
        Assert.Equal(17, state.MovesRemaining);
        Assert.Equal(-5, state.Score);
        Assert.Equal(new[] { "ghost-a" }, state.GhostsEncountered);
    }

    [Fact]
    public void U25_GhostPenaltyThatExhaustsMovesLosesWithZeroRemainingNeverNegative()
    {
        // Approved edge case (option a): the penalty applies even when it takes the budget to zero or below.
        // At (1,3) with 2 moves, Ghost A costs 1 + 2 = 3. Remaining moves clamp to 0 and the game is lost.
        var state = new MansionState(
            new Position(1, 3), 2, 0, Array.Empty<string>(), "playing",
            HasKey: false, DoorOpen: false, GhostsEncountered: Array.Empty<string>());
        var result = Step(Board, state, 'E');
        Assert.True(result.Accepted);
        Assert.Equal(0, result.State.MovesRemaining);
        Assert.Equal("lost", result.State.Status);
        Assert.Equal(-5, result.State.Score);
        Assert.Equal(new[] { "ghost-a" }, result.State.GhostsEncountered);

        // No play continues after a loss.
        var after = Step(Board, result.State, 'W');
        Assert.False(after.Accepted);
        Assert.Equal("GAME_COMPLETE", after.Reason);
        Assert.Equal(result.State, after.State);
    }

    [Fact]
    public void U24_JournalDirectionsAreLegalFromStoredState()
    {
        // Start: only east is legal (north is a wall; west and south leave the board).
        var atStart = MansionRules.LegalDirections(Board, Start());
        Assert.Equal(new[] { "east" }, atStart);

        // (3,1) without the key: north would enter the locked door, so it is excluded.
        var atDoor = Walk(Board, Start(), "E N E E N N");
        var legal = MansionRules.LegalDirections(Board, atDoor);
        Assert.Equal(new[] { "south" }, legal);
        Assert.DoesNotContain("north", legal);

        // Every listed direction must be accepted by the rules.
        foreach (var d in legal)
        {
            var c = d switch { "north" => 'N', "south" => 'S', "east" => 'E', _ => 'W' };
            Assert.True(Step(Board, atDoor, c).Accepted, $"{d} should be legal");
        }
    }
}
