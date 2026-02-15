# Audio System — Introduction

The PGX Audio system manages sound playback, submix routing, and volume control
through a unified subsystem. It integrates with GameFlow for music transitions
and supports per-channel audio profiles.

## Purpose

- Centralized volume and submix management
- GameFlow-driven music transitions (state → music track mapping)
- Blueprint-friendly API for sound designers
- Data-driven configuration via [[Class:UPGXAudioConfigDA]]

## Key Classes

| Class | Role |
|-------|------|
| [[Class:UPGXAudioSubsystem]] | Main subsystem, manages playback and submixes |
| [[Class:UPGXSubmixController]] | Controls a single submix (volume, effects) |
| [[Class:UPGXMusicManager]] | Handles music transitions tied to GameFlow |
| [[Class:UPGXAudioConfigDA]] | Data Asset for submix definitions and defaults |

## Architecture

```pgxgraph
AudioSubsystem -> SubmixController_Master
AudioSubsystem -> SubmixController_Music
AudioSubsystem -> SubmixController_SFX
AudioSubsystem -> SubmixController_Voice
AudioSubsystem -> MusicManager
MusicManager -> GameFlowSubsystem : Listens
```

## Quick Example

```cpp
// Set volume for a submix
auto* Audio = UPGXSubsystemBase::Get<UPGXAudioSubsystem>(this);
Audio->SetSubmixVolume("Music", 0.8f);

// Play music for current game state
Audio->GetMusicManager()->PlayForState(EPGXGameState::InGame);
```

See [[Doc:pgx_audio/submix]] for submix architecture details.
