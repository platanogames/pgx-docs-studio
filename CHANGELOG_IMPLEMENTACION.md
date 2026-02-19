# PGX Docs Studio — Changelog de Implementación

Auditoría completa de todos los cambios realizados durante la sesión de desarrollo.
Ordenado cronológicamente por bloques.

---

## 🐛 Bug Fix: Loading Overlay no visible

**Problema:** La barra de progreso/overlay nunca aparecía visualmente al navegar entre documentos.  
**Root cause:** En localhost, el ciclo completo (DOM update → POST /prepare → GET poll → navigate) terminaba en <4ms — menos de un frame de browser (16.7ms a 60fps). El overlay se añadía al DOM pero el browser nunca lo pintaba antes de que `window.location.assign` disparase la navegación.  
**Segunda causa:** Doble llamada a `navigateWithRealProgress` — el listener global en capture-phase disparaba ANTES del `onclick` inline en los anchor tags.

### Archivos modificados:
- **`app/templates/base.html`**
  - Eliminado doble `requestAnimationFrame` garantiza 2 frames (~33ms) antes del fetch
  - `MIN_DISPLAY_MS = 400` — el overlay siempre es visible al menos 400ms
  - CSS: eliminado `transition: opacity` en show, añadida clase `.is-hiding` para fade-out suave
  - Guard `if (loadingVisible) return` en `hideLoadingOverlay` setTimeout callback
  - Cache-busting `?v={{ request.app.version }}` en CSS link

- **`app/templates/partials/nav_node.html`**
  - Eliminados todos los `onclick="... return handleDocLinkClick(null, this)"` inline
  - Los links ahora dependen exclusivamente del listener global en capture-phase

---

## Bloque 1 — Legibilidad Base

### F1: Syntax Highlighting (Pygments)

**Archivos:** `app/services/renderer.py`, `app/static/css/main.css`

- Pygments v2.19.2 (ya disponible en el entorno)
- Aplicado DESPUÉS de bleach sanitization para evitar que bleach elimine los `<span>` de Pygments
- `html.unescape()` del contenido antes de pasar a Pygments, Pygments re-escapa
- `HtmlFormatter(nowrap=True)` — tokens sin wrapper div
- Patrón: `<pre><code class="language-XXX">` → `<pre class="code-block" data-lang="XXX"><code>...</code></pre>`
- CSS: tema One Dark completo con variables CSS para dark/light theme

### F2: Botón Copiar Código

**Archivos:** `app/templates/doc.html`, `app/static/css/main.css`

- JS puro post-DOM en `doc.html`: inyecta `<button class="copy-btn">` en cada `<pre>`
- Label de lenguaje si `data-lang` está presente
- `navigator.clipboard.writeText()` con feedback visual (✓ Copiado / ✗ Error, 1.5s)

### F3: TOC Scroll Tracking

**Archivos:** `app/templates/doc.html`, `app/static/css/main.css`

- `requestAnimationFrame`-throttled scroll listener sobre `.main` y `window`
- Detecta el heading activo por `getBoundingClientRect().top <= 100`
- Añade clase `.toc-active` al link de TOC correspondiente
- CSS: color accent + punto indicador

---

## Bloque 2 — Navegación Rápida y Feedback

### F4: Quick Switcher (Ctrl+P)

**Archivos:** `app/main.py`, `app/templates/base.html`, `app/static/css/main.css`

- Nuevo endpoint `GET /api/docs-list` → `[{doc_id, title, module_title}]`
- Overlay HTML en `base.html` (antes del loading overlay)
- `Ctrl+P` abre, `Esc` cierra, `↑↓` navega, `Enter` abre doc
- Filtrado `String.includes` case-insensitive en tiempo real, top 12 resultados
- Al seleccionar: usa `navigateWithRealProgress` existente

### F5: Toast "Documento Actualizado"

**Archivos:** `app/main.py`, `app/templates/doc.html`, `app/static/css/main.css`

- Nuevo endpoint `GET /api/doc-version/{module_id}/{chapter_id}` → `{hash, mtime}`
- Polling cada 5s comparando hash de contenido
- Toast fijo en parte superior con botones "Recargar" y "✕"
- Botón Recargar: llama a `navigateWithRealProgress` sobre el doc actual

### F6: Crossrefs UE Oficiales

**Archivos:** `app/services/renderer.py`

- Expandido `CROSSREF_RE` para incluir `UE|UAPI`
- `[[UE:ClassName]]` → link a `dev.epicgames.com/documentation/en-us/unreal-engine/ClassName`
- `[[UAPI:Symbol]]` → link a `dev.epicgames.com/documentation/en-us/unreal-engine/API/Symbol`
- Clase CSS `crossref-ue` con estilos distintivos

---

## Bloque 3 — Ergonomía de Lectura

### F7: Dashboard / Home Page

**Archivos:** `app/main.py`, `app/templates/home.html`, `app/static/css/main.css`

- `GET /` ya no redirige al primer doc — siempre muestra el dashboard
- Secciones: stats (nº módulos + docs), Modificados recientemente (mtime server-side), Vistos recientemente (localStorage), Marcadores (localStorage), grid de módulos
- Nuevo endpoint `GET /api/recent-changes?limit=8`
- "Vistos recientemente": se registra en localStorage `pgxdocs-recents` cada vez que se abre un doc (JS en `doc.html`)
- Diseño: hero + stats + cards grid

### F8: Preferencias de Lectura

**Archivos:** `app/templates/doc.html`, `app/templates/base.html`, `app/static/css/main.css`

- Botón ⚙ en toolbar del doc (junto al bookmark)
- Popover con:
  - **Font size slider** 14–20px
  - **Ancho de línea**: Estrecho (640px) / Normal (100%) / Ancho (1100px)
  - **Fuente**: Sans / Serif
- JS aplica variables CSS: `--prose-font-size`, `--prose-max-width`, `--prose-font-family`
- Persistido en localStorage `pgxdocs-reading-prefs`
- Aplicado en `base.html` antes del primer render (sin parpadeo)

### F9: Focus / Zen Mode

**Archivos:** `app/templates/doc.html`, `app/static/css/main.css`

- Botón ⊡ en toolbar o tecla `F` (cuando foco no está en input)
- Toggle clase `focus-mode` en `<body>`
- CSS: oculta sidebar y TOC, centra contenido (max 760px)
- Persistido en localStorage `pgxdocs-focus`

---

## Bloque 4 — Features Avanzadas

### F10: Tags/Status de Documentos

**Archivos:** `app/models/doc.py`, `app/services/loader.py`, `app/services/renderer.py`, `app/templates/doc.html`, `app/static/css/main.css`

- **Frontmatter YAML** al inicio del fichero MD:
  ```yaml
  ---
  status: draft
  tags: [unreal, gameplay, c++]
  title: Mi Documento (opcional)
  ---
  ```
- `loader.py`: parse con `PyYAML 6.0.3`, extrae `status`, `tags`, `title`
- `DocRecord` con nuevo campo `status: str = ""`
- `renderer.py`: strip de frontmatter antes de renderizar
- Template: badge de status con color según valor (`draft`→naranja, `stable`→verde, `deprecated`→rojo) + chips de tags con color accent

### F11: Anotaciones Personales

**Archivos:** `app/templates/doc.html`, `app/static/css/main.css`

- Botón ✏ discreto junto a cada `h2`/`h3` (visible solo en hover)
- Click: textarea inline (Ctrl+Enter guardar · Esc cancelar)
- Guardado en localStorage `pgxdocs-notes[doc_id][heading_anchor]`
- Notas existentes: callout naranja/amarillo debajo del heading, con `textContent` (no innerHTML, seguro XSS)

### F12: Diagramas Mermaid.js

**Archivos:** `app/services/renderer.py`, `app/templates/doc.html`, `app/static/css/main.css`

- En `renderer.py`: bloques ` ```mermaid ``` ` → `<div class="mermaid">contenido_escapado</div>` (gestionado en `_apply_syntax_highlighting`)
- El contenido es HTML-escaped para embedding seguro; Mermaid lee `textContent` (que desescapa automáticamente)
- En `doc.html`: carga Mermaid@10 desde CDN **condicionalmente** (solo si hay `.mermaid` en la página)
- Tema dark/light automático sincronizado con el tema de la app

### F13: Export PDF / Print Mode

**Archivos:** `app/templates/doc.html`, `app/static/css/main.css`

- Botón 🖨 en toolbar → `window.print()`
- CSS `@media print` completo:
  - Oculta: sidebar, TOC, toolbar, bookmarks, loading overlay, quick switcher, botones de anotación
  - Fondo blanco, texto oscuro, código con fondo claro
  - URLs de links externos visibles (via `::after { content: " (" attr(href) ")" }`)
  - `page-break-avoid` en headings y bloques de código

---

## Arquitectura Final de la App

### Stack
- **Backend:** FastAPI + Jinja2 templates
- **Markdown render:** markdown-it-py → bleach (sanitize) → Pygments (syntax highlight)
- **Diagrams:** pgxgraph custom + Mermaid.js (client-side CDN)
- **Search:** SQLite FTS5 via custom `SearchIndex`
- **File watching:** `DocWatcher` con rescan parcial/total
- **Cache:** `RenderCache` (filesystem, keyed por `doc_id + content_hash`)

### Ficheros Clave Modificados

| Fichero | Cambios principales |
|---------|---------------------|
| `app/main.py` | `home()` sin redirect, endpoints `/api/docs-list`, `/api/doc-version`, `/api/recent-changes` |
| `app/models/doc.py` | Campo `status: str = ""` en `DocRecord` |
| `app/services/loader.py` | Frontmatter YAML parsing (`_parse_frontmatter`) |
| `app/services/renderer.py` | Pygments, mermaid, UE crossrefs, frontmatter strip |
| `app/templates/base.html` | Loading overlay fix (rAF+minDisplay), Quick Switcher, reading prefs restore |
| `app/templates/doc.html` | Copy code, TOC tracking, reading prefs, focus mode, annotations, mermaid CDN, print btn, track recents, doc-meta |
| `app/templates/home.html` | Dashboard completo con recientes/bookmarks/módulos |
| `app/templates/partials/nav_node.html` | Eliminados onclick inline (fix doble-call) |
| `app/static/css/main.css` | ~500 líneas añadidas: todos los estilos de las features |
| `FEATURES_ROADMAP.md` | Roadmap de ideas original |

### localStorage Keys Utilizadas

| Key | Contenido |
|-----|-----------|
| `pgxdocs-theme` | `"dark"` / `"light"` |
| `pgxdocs-folders` | Estado expand/collapse del árbol de navegación |
| `pgxdocs-bookmarks` | `[{doc_id, title}]` |
| `pgxdocs-recents` | `[{doc_id, title, module_title}]` (max 10) |
| `pgxdocs-reading-prefs` | `{fontSize, lineWidth, fontFamily}` |
| `pgxdocs-focus` | `"0"` / `"1"` |
| `pgxdocs-notes` | `{doc_id: {heading_anchor: "texto"}}` |

### Tests
- 8 tests unitarios pasando (`python -m pytest tests/ -q --ignore=tests/test_api.py`)
- `test_api.py` excluido por dependencia faltante (`asgi_lifespan`)
