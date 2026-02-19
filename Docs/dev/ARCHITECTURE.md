```md
# PGX Docs Studio (Python) — Especificación Técnica (para Claude)

## 0) Propósito
Construir una **aplicación local** (desktop-friendly vía navegador) que convierta documentación en `.md` (masiva) en una **experiencia de lectura visual atractiva**, con:
- Navegación estructurada (módulos/capítulos/anchors)
- Búsqueda full-text rápida
- Cross-references internas (Doc/Class/BP/URLs)
- Validación (links rotos, assets faltantes, docs huérfanos)
- Render de diagramas **sin depender de Mermaid premium** (render local ilimitado)
- Export opcional a “sitio estático” (HTML)

Fuente de verdad: **Markdown + manifests** versionados en Git.

---

## 1) Principios no negociables
1. **Síntesis sin pérdida de contexto**: documentación interna del proyecto (spec + decisions) siempre actualizada; no se “compacta” sin actualizar primero los `.md` críticos.
2. **Local-first**: sin servicios externos obligatorios; todo render e index se hace local.
3. **Escalabilidad**: soportar miles de `.md` sin bloquear UI.
4. **Seguridad**: sandbox de paths + sanitización HTML + política de links externos.
5. **MVP incremental**: cada hito compila/ejecuta y añade valor.

---

## 2) Alcance 1.0 (freeze)
Incluye:
- Viewer HTML (Markdown → HTML) con tema dark/light
- Sidebar Tree (módulos/capítulos)
- Search (SQLite FTS o Whoosh) + filtros por módulo/tag
- Live Reload (watcher) con debounce
- Crossrefs `[[...]]` (Doc/Class/BP/URL)
- Diagramas: **Graphviz** (DOT generado desde bloques en Markdown) + soporte imágenes locales
- Validator + reporte JSON
- Cache incremental de index (no reindex completo si no cambió)

No incluye:
- Mermaid/PlantUML inline complejo (solo si se decide más adelante)
- Editor de Markdown integrado (solo lectura)
- LLM / tooling avanzado

---

## 3) Glosario (términos del sistema)
### 3.1 Documentación
- **Markdown Source (.md)**: archivo fuente de verdad versionado.
- **Documentation Module**: agrupación lógica (Core, GameFlow, Audio…).
- **Documentation Chapter**: un `.md` que representa un capítulo/sección.
- **Documentation Tree**: jerarquía navegable de módulos/capítulos.
- **DocId**: identificador estable `module_id/chapter_id`.
- **Manifest**: JSON que define orden/metadata de un módulo.

### 3.2 Render y UI
- **Renderer**: motor que transforma Markdown a HTML (sanitizado).
- **Theme**: estilos visuales (dark/light).
- **Anchors**: IDs de headings para navegación `#anchor`.
- **TOC (Table of Contents)**: lista de headings del documento.

### 3.3 Búsqueda e index
- **Search Index**: base de datos de texto para búsqueda rápida.
- **Incremental Index**: reindexa solo documentos modificados.
- **Cache**: persistencia del índice (SQLite) y metadata de archivos.

### 3.4 Diagramas
- **Diagram Block**: bloque especial dentro del Markdown para generar un diagrama.
- **Graph Model**: grafo interno (nodos/aristas) derivado del bloque.
- **DOT**: lenguaje de Graphviz para render.
- **SVG/PNG Output**: artefacto renderizado insertado en HTML.

### 3.5 Crossrefs y validación
- **Crossref**: enlace interno tipo `[[Doc:...]]` o `[[Class:...]]`.
- **Link Resolver**: sistema que interpreta crossrefs y genera URL interna.
- **Validator**: detecta links rotos, assets faltantes, anchors inexistentes.
- **Coverage (opcional)**: % de entidades/clases con doc (futuro, no 1.0).

### 3.6 Seguridad
- **Path Sandbox**: solo permite cargar assets dentro de roots permitidos.
- **HTML Sanitization**: elimina/escapa HTML peligroso.
- **External Link Policy**: por defecto bloquea links externos o pide confirmación.

---

## 4) Formato de documentación (convenciones)
### 4.1 Estructura recomendada
```

Docs/PGX/
pgxdocs.manifest.json
Modules/
Core/
module.manifest.json
00_Intro.md
01_Architecture.md
Images/
GameFlow/
module.manifest.json
00_Intro.md
01_Channels.md
Images/

```

### 4.2 DocId
- Estable: `<module_id>/<chapter_id>`
- Ejemplos:
  - `pgx_core/architecture`
  - `pgx_gameflow/channels`

### 4.3 Crossrefs (sintaxis única)
- Doc: `[[Doc:pgx_gameflow/channels]]`
- Doc + anchor: `[[Doc:pgx_gameflow/channels#batch-execution]]`
- URL externa (si enabled): `[[Url:https://...]]`
- Class/Blueprint (modo “placeholder” 1.0 si no hay integración con UE):
  - `[[Class:UPGXGameFlowSubsystem]]`
  - `[[BP:/Game/PGX/UI/BP_Widget]]`

> Nota: en 1.0, `Class:` y `BP:` se resuelven como “buscables”/metadata (no abrir UE). Se pueden mapear a “páginas” o a enlaces personalizados.

---

## 5) Diagramas sin Mermaid premium (decisión 1.0)
### 5.1 Decisión
Render local ilimitado con **Graphviz**.
- Python: `graphviz` + (opcional) `networkx` para análisis.
- Salida preferida: **SVG** (mejor para HTML).

### 5.2 Bloques soportados (MVP)
Bloque “pgxgraph” en Markdown:
```

```pgxgraph
GameFlow -> Audio
GameFlow -> SaveSystem
Audio -> Submix
```

````

Reglas:
- Una línea = una arista `A -> B`
- Admite etiquetas opcionales:
  - `A -> B : Loads`
  - `A -> B [style=dashed]` (opcional)

Transformación:
- Parse bloque → construir DOT → render SVG → insertar `<img src="/assets/...svg">`

### 5.3 Carpeta de salida de diagramas
- Cache generado:
  - `.pgxdocs/cache/diagrams/<hash>.svg`
- Asociado a `DocId + hash del bloque`.

---

## 6) Arquitectura de la app (Python)
### 6.1 Stack recomendado (local-first)
- Backend: **FastAPI**
- Templates: Jinja2 (MVP) o frontend ligero (HTMX opcional)
- Markdown → HTML: `markdown-it-py` (recomendado) o `mistune`
- Sanitización: `bleach`
- Search: **SQLite FTS5** (recomendado) o Whoosh
- Watcher: `watchdog`
- Graphviz: `graphviz` (requiere binario Graphviz instalado)

### 6.2 Componentes (servicios)
- **DocRegistry**
  - Carga manifests
  - Construye tree
  - Mapea DocId ↔ path
- **DocLoader**
  - Lee `.md`
  - Extrae headings/anchors
  - Extrae diagram blocks y crossrefs
- **Renderer**
  - Markdown→HTML
  - Inserta diagramas renderizados
  - Sanitiza HTML
- **SearchIndex**
  - SQLite FTS con incremental update
  - Ranking: title > headings > body
- **Watcher**
  - Detecta cambios con debounce
  - Re-render + reindex parcial
- **Validator**
  - Links rotos (Doc/anchor/asset)
  - Report JSON
- **SecurityPolicy**
  - sandbox paths
  - external links policy

---

## 7) Modelo de datos (mínimo)
### 7.1 Doc record
- `doc_id`
- `module_id`
- `chapter_id`
- `abs_path`
- `title`
- `headings[]`
- `plain_text`
- `tags[]`
- `modified_time`
- `content_hash`

### 7.2 Search schema (SQLite)
Tabla `docs`:
- `doc_id TEXT PRIMARY KEY`
- `title TEXT`
- `module_id TEXT`
- `tags TEXT`
- `modified_time INTEGER`
- `content_hash TEXT`

FTS table `docs_fts`:
- `doc_id`
- `title`
- `headings`
- `body`

---

## 8) Endpoints (FastAPI) — MVP
- `GET /` → redirect a primer doc o home
- `GET /docs/{doc_id}` → render doc
- `GET /search?q=...&module=...&tag=...` → results
- `GET /assets/{path}` → servir imágenes + diagram cache (sandbox)
- `POST /validate` → ejecuta validator, devuelve JSON
- `GET /status` → index progress, watcher status

---

## 9) UI (MVP)
- Sidebar tree (módulos/capítulos)
- Search bar
- Content panel (HTML)
- Breadcrumb (módulo > capítulo)
- TOC interno del doc (headings clicables)
- Botones: Reload / Validate / Settings
- Tema dark/light

---

## 10) Seguridad (obligatorio)
- Sandbox: servir assets SOLO dentro de roots permitidos
- Sanitización HTML:
  - bloquear scripts/iframes/events
- External links:
  - disabled por defecto
  - si enabled: `rel="noopener noreferrer"`, opcional confirm

---

## 11) Validación (obligatorio)
Detectar:
- `[[Doc:...]]` inexistente
- `[[Doc:...#anchor]]` anchor inexistente
- imágenes faltantes
- diagram blocks que fallan (Graphviz errors)
- docs huérfanos (en disco pero no en manifest) (warning)

Reporte JSON:
```json
{
  "timestamp": "...",
  "broken_links": [{"doc_id":"...","link":"..."}],
  "missing_assets": [{"doc_id":"...","asset":"..."}],
  "diagram_errors": [{"doc_id":"...","block_hash":"...","error":"..."}],
  "orphan_docs": ["..."]
}
```

---

## 12) Performance targets (métricas)
- Index inicial 1000 docs < 3s (máquina dev)
- Search < 100ms
- Open doc cache warm < 200ms
- Watcher refresh < 1s

Reglas:
- No cargar todos los `.md` en memoria permanente.
- Cache de render por DocId (LRU simple opcional).

---

## 13) Plan de implementación (commits / fases)
### Fase 1 — Skeleton
1) bootstrap repo + venv + FastAPI + servir “hello”
2) settings: doc roots + sample docs
3) registry scan + tree endpoint
4) markdown render + HTML page

### Fase 2 — Search
5) SQLite + FTS schema
6) index build incremental + search UI

### Fase 3 — Diagrams
7) parse `pgxgraph` blocks
8) render DOT→SVG cache + insert en HTML
9) validator de diagramas

### Fase 4 — Watcher + Validation
10) watchdog + debounce + reindex parcial
11) validator completo + reporte JSON + panel UI

DoD 1.0:
- viewer+tree+search+diagrams+watcher+validator+security

---

## 14) Entregables en repo (archivos obligatorios)
- `README.md` (setup + run)
- `SPEC.md` (este documento, actualizado)
- `CONVENTIONS.md` (estructura docs + crossrefs + diagram blocks)
- `MANIFEST_SCHEMA.json` (schema)
- `QA_CHECKLIST.md` (pruebas manuales)
- `CHANGELOG.md` (hitos)

Regla: antes de refactors grandes, actualizar `SPEC.md` y `CHANGELOG.md`.

---

## 15) Restricciones de ejecución para Claude
- No añadir features fuera del scope 1.0.
- No introducir dependencias externas innecesarias.
- Mantener commits pequeños y compilables.
- Prioridad: robustez, escalabilidad, trazabilidad.

---

## 16) Setup esperado (comandos)
- `python -m venv .venv`
- `pip install -r requirements.txt`
- `uvicorn app.main:app --reload`
- (Graphviz binario instalado en el sistema)

---

## 17) Requirements (lista inicial)
- fastapi
- uvicorn
- markdown-it-py
- jinja2
- bleach
- watchdog
- graphviz
- sqlite-utils (opcional)
- pydantic

---

## 18) Ejemplo de documento (para test)
Archivo: `Docs/PGX/Modules/Core/01_Architecture.md`

Contenido:
- H1 title
- 2 headings
- 1 crossref `[[Doc:pgx_core/intro]]`
- 1 imagen `Images/overview.png`
- 1 bloque `pgxgraph`

---

## 19) Decisiones cerradas (resumen)
- Render: Markdown→HTML + sanitización
- Diagramas: pgxgraph → Graphviz SVG local
- Search: SQLite FTS incremental
- Watcher: watchdog + debounce
- Security: sandbox + external links off por defecto
- Convenciones: manifest + DocId estable

FIN
```
````
