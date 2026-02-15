# Diagram Guide

Guide for creating diagrams in PGX Docs Studio using the `pgxgraph` code block syntax.

## Basic Syntax

Diagrams are defined inside fenced code blocks with the `pgxgraph` language tag:

````markdown
```pgxgraph
A -> B
B -> C
```
````

This produces a directed graph rendered via Graphviz (DOT format).

## Edges

### Simple Edges

```
A -> B
```

Draws a directed edge from node A to node B.

### Labeled Edges

```
A -> B : Manages
Client -> Server : HTTP Request
```

Add a label after ` : ` (space-colon-space).

### Styled Edges

```
A -> B [style=dashed]
A -> B [style=bold]
A -> B [color=red]
```

DOT attributes in square brackets after the edge definition.

### Multiple Edges

```pgxgraph
Player -> InputSystem
InputSystem -> GameState
GameState -> UI : Updates
GameState -> Audio : Triggers
```

## Nodes

### Implicit Nodes

Nodes are created automatically when referenced in edges. Their display name matches the identifier.

### Node Attributes

```
PlayerController [shape=box, color=blue]
GameMode [shape=ellipse]
HUD [shape=diamond, color=green]
```

Supported DOT shape attributes include: `box`, `ellipse`, `diamond`, `hexagon`, `octagon`, `plaintext`, `record`.

### Color Attributes

```
CriticalSystem [color=red]
OptionalSystem [color=gray]
```

Colors follow DOT/Graphviz naming: `red`, `blue`, `green`, `gray`, `orange`, `purple`, etc.

## Comments

Lines starting with `#` or `//` are ignored:

```pgxgraph
# This is a comment
// This is also a comment
Player -> World
World -> Physics  # inline comments NOT supported
```

## Complete Example

````markdown
```pgxgraph
# PGX Core Architecture
PGXSubsystem [shape=box, color=blue]
GameFlow [shape=box]
AudioManager [shape=box]
EventBus [shape=hexagon, color=green]

PGXSubsystem -> GameFlow : Manages
PGXSubsystem -> AudioManager : Manages
GameFlow -> EventBus : Publishes
AudioManager -> EventBus : Subscribes
EventBus -> GameFlow [style=dashed]
```
````

## Supported DOT Attributes

### Node Attributes

| Attribute | Values | Description |
|-----------|--------|-------------|
| `shape` | `box`, `ellipse`, `diamond`, `hexagon`, `octagon`, `plaintext` | Node shape |
| `color` | Any DOT color name | Border/outline color |
| `style` | `filled`, `bold`, `dashed` | Visual style |
| `label` | `"Custom Label"` | Override display text |

### Edge Attributes

| Attribute | Values | Description |
|-----------|--------|-------------|
| `style` | `dashed`, `bold`, `dotted` | Line style |
| `color` | Any DOT color name | Line color |
| `label` | `"Custom Label"` | Edge label (alternative to ` : ` syntax) |

## Theme Compatibility

Diagrams automatically adapt to the current theme:

- **Dark theme**: Light text and borders on dark background
- **Light theme**: Dark text and borders on light background

The color inversion is handled via CSS, so custom `color` attributes on nodes/edges may appear differently between themes.

## Caching

Rendered SVG diagrams are cached by content hash in `.pgxdocs/cache/diagrams/`. The cache is invalidated automatically when diagram content changes.

## Fallback Without Graphviz

If Graphviz is not installed on the system, diagrams render as a text-based fallback showing the edge list:

```
A → B
B → C : Label
```

To enable full SVG rendering, install Graphviz and ensure `dot` is available in the system PATH.

## Best Practices

- Keep diagrams focused: 5-15 nodes maximum for readability
- Use meaningful node names that match your code (`UPGXSubsystem`, not `Sys1`)
- Use `shape=box` for concrete systems, `shape=hexagon` for abstract/bus concepts
- Use `style=dashed` for optional or weak dependencies
- Add labels to edges when the relationship isn't obvious from context
- Use comments to document the diagram's purpose
- Group related nodes visually by ordering edges logically
