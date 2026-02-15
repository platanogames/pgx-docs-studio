# Channels & Execution

Channels are the core execution model of the GameFlow system.
Each channel represents an independent state track that can transition between states.

## Channel Architecture

A channel is a **named, ordered state machine** that:

1. Holds a current state (`EPGXGameState`)
2. Validates requested transitions against rules
3. Fires delegates on enter/exit/complete
4. Can be paused, resumed, or reset independently

## Execution Flow

When a transition is requested:

```
RequestTransition(ChannelName, NewState)
    → Validate(CurrentState, NewState)
    → OnStateExiting(CurrentState)
    → [Transition Logic]
    → OnStateEntered(NewState)
    → OnTransitionCompleted(ChannelName, OldState, NewState)
```

## Channel Types

| Channel | Purpose | Default State |
|---------|---------|---------------|
| `Gameplay` | Core game phases | `None` |
| `UI` | Menu/HUD state | `MainMenu` |
| `Cinematic` | Cutscene control | `Idle` |
| `Loading` | Asset streaming | `Idle` |

## Delegates

| Delegate | Signature | Fired When |
|----------|-----------|------------|
| `OnStateEntered` | `(FName Channel, EPGXGameState State)` | New state activated |
| `OnStateExiting` | `(FName Channel, EPGXGameState State)` | Current state deactivating |
| `OnTransitionCompleted` | `(FName Channel, EPGXGameState Old, EPGXGameState New)` | Full transition done |
| `OnTransitionFailed` | `(FName Channel, FString Reason)` | Validation rejected |

## Configuration

Channels are defined in [[Class:UPGXGameFlowConfigDA]]:

```cpp
UPROPERTY(EditDefaultsOnly)
TArray<FPGXChannelDefinition> Channels;

// Each definition includes:
// - Name (FName)
// - InitialState (EPGXGameState)
// - AllowedTransitions (TArray<FPGXTransitionRule>)
```

## Gotchas

1. **Queued execution**: `RequestTransition` does NOT change state immediately.
   The transition is queued and processed next tick. Check `OnTransitionCompleted`.

2. **Validation uses `IsInBranch`**: Transition rules check string prefix (`IsInBranch`),
   NOT `MatchesTag`. This means `"Gameplay.Combat"` matches `"Gameplay"` but not vice versa.

3. **Channel ordering matters**: Channels execute transitions in manifest order.
   If `Gameplay` depends on `Loading` completing first, ensure `Loading` has lower order.

See also: [[Doc:pgx_core/architecture]] | [[Doc:pgx_audio/intro]]
