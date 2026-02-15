# PGX Core — Introduction

PGX (Plugin-based Game eXtension) is a modular C++ framework for Unreal Engine 5.6.
It provides a set of interconnected subsystems designed for scalable game development.

## Philosophy

PGX follows three core principles:

1. **Plugin isolation** — each system lives in its own plugin with clear boundaries
2. **Data-driven configuration** — behavior controlled via Data Assets, not hardcoded values
3. **Subsystem topology** — all systems communicate through a defined dependency graph

## Module Overview

| Module | Purpose | Status |
|--------|---------|--------|
| Core | Base classes, topology, shared types | Implemented |
| GameFlow | Game state machine, channels, transitions | Implemented |
| Audio | Sound management, submix routing | Implemented |
| SaveSystem | Persistent data, slot management | Planned |

For architecture details, see [[Doc:pgx_core/architecture]].

## Key Classes

The framework is built around these base types:

- [[Class:UPGXSubsystemBase]] — base class for all PGX subsystems
- [[Class:UPGXConfigDA]] — base data asset for system configuration
- [[Class:FPGXDelegateHub]] — centralized delegate registry

## Quick Start

```cpp
// Get any PGX subsystem
auto* GameFlow = UPGXSubsystemBase::Get<UPGXGameFlowSubsystem>(WorldContext);

// Access configuration
const auto* Config = GameFlow->GetConfig<UPGXGameFlowConfigDA>();
```

> **Note:** All PGX subsystems are World Subsystems. They initialize automatically
> when the world is created and shut down when destroyed.
