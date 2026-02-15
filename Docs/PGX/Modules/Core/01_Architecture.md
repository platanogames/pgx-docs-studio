# Architecture Overview

This document describes the architectural foundation of the PGX Framework,
including the subsystem topology, initialization order, and cross-module rules.

## Subsystem Topology

All PGX subsystems follow a strict dependency graph. No circular dependencies are allowed.

```pgxgraph
Core -> GameFlow
Core -> Audio
Core -> SaveSystem
GameFlow -> Audio : Triggers
GameFlow -> SaveSystem : Persists
Audio -> Submix
```

## Initialization Order

Subsystems initialize in dependency order during `UWorld::InitializeSubsystems`:

1. **PGX Core** — registers shared types and delegate hub
2. **GameFlow** — sets up state machine and channels
3. **Audio** — initializes submix graph and sound managers
4. **SaveSystem** — loads save slots and restores state

## Base Architecture

### UPGXSubsystemBase

Every PGX system extends this base class:

```cpp
UCLASS(Abstract)
class UPGXSubsystemBase : public UWorldSubsystem
{
    GENERATED_BODY()
public:
    virtual void Initialize(FSubsystemCollectionBase& Collection) override;
    virtual void Deinitialize() override;

    template<typename T>
    static T* Get(const UObject* WorldContext);

protected:
    virtual void OnPGXInit() {}
    virtual void OnPGXShutdown() {}
};
```

### Configuration Pattern

Each subsystem loads its configuration from a Data Asset:

| Config Class | Controls | Location |
|-------------|----------|----------|
| `UPGXCoreConfigDA` | Debug flags, log verbosity | `/Game/PGX/Config/` |
| `UPGXGameFlowConfigDA` | Channels, transitions | `/Game/PGX/Config/` |
| `UPGXAudioConfigDA` | Submix routing, volumes | `/Game/PGX/Config/` |

## Cross-Module Rules

1. **No upward dependencies** — a lower-layer module must never reference a higher one
2. **Events over direct calls** — prefer delegates for cross-module communication
3. **Config isolation** — each module reads only its own Data Asset
4. **Shared types in Core** — enums and structs used by multiple modules live in Core

See also: [[Doc:pgx_gameflow/intro]] | [[Doc:pgx_audio/intro]]
