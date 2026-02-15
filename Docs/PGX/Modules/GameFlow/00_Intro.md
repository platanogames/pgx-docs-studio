# GameFlow System — Introduction

The GameFlow system manages game state transitions through a channel-based architecture.
It is the primary orchestrator for gameplay phases (menus, loading, gameplay, cinematics).

## Purpose

GameFlow answers the question: **"What state is the game in, and what happens next?"**

It provides:
- A hierarchical state machine
- Named channels for parallel state tracks
- Transition validation and rollback
- Integration with Audio (music transitions) and SaveSystem (state persistence)

## Key Classes

| Class | Role |
|-------|------|
| [[Class:UPGXGameFlowSubsystem]] | Main subsystem, owns the state machine |
| [[Class:UPGXGameFlowChannel]] | A single state track (e.g., "Gameplay", "UI") |
| [[Class:FPGXGameFlowTransition]] | Defines a state change with conditions |
| [[Class:UPGXGameFlowConfigDA]] | Data Asset for channel definitions |

## Quick Example

```cpp
// Request a state transition
auto* GF = UPGXSubsystemBase::Get<UPGXGameFlowSubsystem>(this);
GF->RequestTransition("Gameplay", EPGXGameState::InGame);

// Listen for transitions
GF->OnTransitionCompleted.AddDynamic(this, &AMyActor::HandleTransition);
```

## Architecture

```pgxgraph
GameFlowSubsystem -> Channel_Gameplay
GameFlowSubsystem -> Channel_UI
GameFlowSubsystem -> Channel_Cinematic
Channel_Gameplay -> TransitionValidator
Channel_UI -> TransitionValidator
```

For channel execution details, see [[Doc:pgx_gameflow/channels]].

> **Gotcha:** Transition requests are queued, not immediate.
> The state change happens on the next tick after validation passes.
