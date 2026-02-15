# Authoring Guide

Guide for writing and organizing documentation in PGX Docs Studio.

## Supported Markdown

PGX Docs Studio renders standard Markdown via `markdown-it-py`. The following elements are fully supported:

### Headings

```markdown
# Heading 1
## Heading 2
### Heading 3
#### Heading 4
```

Headings automatically get anchor IDs and appear in the right-side Table of Contents (TOC).

### Text Formatting

```markdown
**Bold text**
*Italic text*
`inline code`
~~Strikethrough~~
```

### Code Blocks

Fenced code blocks with optional language hint:

````markdown
```cpp
void MyFunction() {
    UE_LOG(LogTemp, Warning, TEXT("Hello"));
}
```
````

### Lists

```markdown
- Unordered item
- Another item
  - Nested item

1. Ordered item
2. Another item
```

### Tables

```markdown
| Column A | Column B | Column C |
|----------|----------|----------|
| Cell 1   | Cell 2   | Cell 3   |
| Cell 4   | Cell 5   | Cell 6   |
```

### Blockquotes

```markdown
> This is a blockquote.
> It can span multiple lines.
```

### Links and Images

```markdown
[Link text](https://example.com)
![Alt text](image.png)
```

### Horizontal Rules

```markdown
---
```

## Crossref Syntax

PGX Docs Studio supports special crossref syntax for linking between documents and referencing code entities.

### Document Links

Link to another document by its DocId (`module_id/chapter_id`):

```markdown
See [[Doc:pgx_core/architecture]] for details.
```

This renders as a clickable internal link.

### Class References

Reference a C++ class:

```markdown
The [[Class:UPGXSubsystem]] manages the lifecycle.
```

Renders as a green-styled monospace span.

### Blueprint Path References

Reference a Blueprint asset path:

```markdown
Use [[BP:/Game/PGX/BP_MainController]] as the base.
```

Renders as an orange-styled monospace span.

### URL References

External links with crossref syntax:

```markdown
See [[Url:https://docs.unrealengine.com]] for UE docs.
```

## Manifest Structure

### Root Manifest (`pgxdocs.manifest.json`)

Placed at the doc root directory:

```json
{
    "id": "pgx",
    "title": "PGX Framework Documentation",
    "version": "1.0",
    "modules_dir": "Modules",
    "modules": ["Core", "GameFlow", "Audio"]
}
```

| Field | Description |
|-------|-------------|
| `id` | Unique identifier for the doc tree |
| `title` | Display title |
| `version` | Documentation version |
| `modules_dir` | Subdirectory containing module folders |
| `modules` | List of module folder names to load |

### Module Manifest (`module.manifest.json`)

Placed inside each module directory:

```json
{
    "id": "pgx_core",
    "title": "PGX Core",
    "order": 1,
    "chapters": [
        {
            "id": "architecture",
            "title": "Architecture Overview",
            "file": "Architecture.md"
        }
    ]
}
```

| Field | Description |
|-------|-------------|
| `id` | Module identifier (used in DocId) |
| `title` | Display title in sidebar |
| `order` | Sort order (lower = first) |
| `chapters` | Array of chapter definitions |

Each chapter has `id`, `title`, and `file` (relative path to the `.md` file).

## Auto-Discovery Mode

When no `pgxdocs.manifest.json` is present in a doc root, PGX Docs Studio automatically discovers `.md` files:

- Each folder containing `.md` files becomes a module
- Module title is derived from the relative folder path (parts joined by " / ")
- Chapter titles come from filenames: `my-feature.md` becomes "My Feature"
- Subdirectories with their own `pgxdocs.manifest.json` are loaded via manifest
- Folders named in `ignored_paths` are skipped (default: `__pycache__`, `.git`, `.venv`, `node_modules`)

## File Naming Conventions

- Use kebab-case or snake_case for filenames: `getting-started.md`, `core_systems.md`
- Filenames are converted to titles automatically (dashes/underscores become spaces, then title-cased)
- For manifest-based docs, the `title` field overrides the filename-derived title

## TOC Best Practices

- Start each document with a single `# H1` heading (used as page title)
- Use `## H2` for major sections
- Use `### H3` for subsections
- Avoid skipping levels (e.g., jumping from H1 to H3)
- Keep heading text concise — long headings may wrap in the TOC panel
