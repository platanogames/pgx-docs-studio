# Submix Architecture

The submix system provides a hierarchical audio routing graph managed entirely
through Data Assets. Each submix has its own controller with independent
volume, effects chain, and mute state.

## Submix Graph

```pgxgraph
Master -> Music
Master -> SFX
Master -> Voice
Master -> Ambient
SFX -> UI_SFX
SFX -> Gameplay_SFX
Ambient -> Environment
Ambient -> Weather
```

## Submix Controller

Each node in the graph is managed by a `UPGXSubmixController`:

```cpp
UCLASS()
class UPGXSubmixController : public UObject
{
    GENERATED_BODY()
public:
    void SetVolume(float Volume);     // 0.0 - 1.0
    void SetMuted(bool bMuted);
    void FadeTo(float Target, float Duration);
    float GetCurrentVolume() const;
    bool IsMuted() const;

    UPROPERTY(BlueprintAssignable)
    FOnVolumeChanged OnVolumeChanged;
};
```

## Configuration

Submixes are defined in `UPGXAudioConfigDA`:

| Property | Type | Description |
|----------|------|-------------|
| `SubmixDefinitions` | `TArray<FPGXSubmixDef>` | All submix nodes |
| `DefaultVolumes` | `TMap<FName, float>` | Initial volume per submix |
| `MusicStateMap` | `TMap<EPGXGameState, TSoftObjectPtr<USoundBase>>` | GameFlow → music mapping |

## Volume Propagation

Volume is multiplicative down the hierarchy:

```
Effective Volume = Node Volume × Parent Effective Volume
```

If `Master = 0.8` and `Music = 0.5`, effective music volume is `0.4`.

## Gotchas

1. **FadeTo is async**: `FadeTo(0.0, 2.0)` returns immediately. Listen to
   `OnVolumeChanged` or use `OnFadeCompleted` to know when it finishes.

2. **Mute propagates downward**: Muting `SFX` also silences `UI_SFX` and
   `Gameplay_SFX`. Unmuting a child does NOT override a muted parent.

3. **Blueprint volume is 0-100**: The C++ API uses `0.0-1.0` but Blueprint
   nodes expose `0-100` for designer convenience. Conversion is automatic.

See also: [[Doc:pgx_core/architecture]] | [[Doc:pgx_gameflow/channels]]
