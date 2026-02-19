# PGX Docs Studio — Features Roadmap

Ideas de mejora ordenadas por impacto. Contexto de uso: dev/arquitecto de Unreal Engine,
flujo intensivo con LLMs que generan markdown, consulta rápida de documentación técnica.

---

## 🔴 Prioridad Alta — Impacto diario

### 1. Syntax Highlighting en bloques de código

**Por qué**: Los docs de UE tienen C++, Blueprint pseudocódigo, INI, JSON, HLSL. Sin
colorear son ilegibles. Es la mejora de legibilidad más impactante.

**Cómo**: Integrar [Shiki](https://shiki.matsu.io/) (server-side, sin JS extra en cliente)
o [Prism.js](https://prismjs.com/) (client-side, más simple de integrar).
- Shiki renderiza el HTML coloreado en Python durante el render del MD → sin JS extra,
  zero flash, compatible con el render_cache ya existente.
- Lenguajes prioritarios: `cpp`, `c++`, `ini`, `json`, `glsl`, `hlsl`, `python`, `bash`
- Tema recomendado: Tokyo Night / One Dark (ya encaja con la paleta actual)

**Archivos afectados**: `renderer.py`, `main.css`

---

### 2. Quick Switcher — Ctrl+P

**Por qué**: Navegar el árbol lateral para docs que ya sabes que existen es lento.
VS Code lo resuelve con Ctrl+P. Para tu flujo de "quiero ver X clase ahora" es esencial.

**Cómo**: Overlay JS con input de búsqueda fuzzy sobre el índice de docs ya registrados.
- Reutiliza el `SearchIndex` (ya tienes full-text search)
- O más simple: lista flat de todos los `doc_id` + títulos, filtrado client-side con
  una librería micro como `fzf-js` o incluso un simple `String.includes` case-insensitive
- Activa con `Ctrl+P`, cierra con `Escape`
- Muestra: icono de módulo + título del capítulo + ruta
- Resultado seleccionado navega usando el sistema de progreso ya existente

**Archivos afectados**: `base.html`, `main.css`, nuevo endpoint `/api/docs-list`

---

### 3. Botón "Copiar código"

**Por qué**: Copiar snippets de C++ o configs de `DefaultGame.ini` hacia el editor es
continuo. Hacer selección manual + Ctrl+C en bloques de código es fricción pura.

**Cómo**: JS puro post-render que inyecta un botón `<button>` en cada `<pre>` con
`navigator.clipboard.writeText()`. Feedback visual al copiar (checkmark por 1.5s).
- Se puede hacer como post-procesado en el renderer Python (`renderer.py`) añadiendo
  un wrapper `<div class="code-block">` con el botón incluido en el HTML
- O con JS en `doc.html` que itera `document.querySelectorAll('pre')`

**Archivos afectados**: `doc.html` o `renderer.py`, `main.css`

---

### 4. Dashboard / Página de inicio

**Por qué**: Actualmente la app redirige al primer doc. Una home útil mejora la
orientación y el acceso rápido.

**Contenido sugerido**:
- **Recientes** (últimos 6-8 docs visitados, almacenados en `localStorage`)
- **Bookmarks** (los que ya tienes, mostrados como cards)
- **Modificados recientemente** (el watcher ya detecta cambios → exponerlos vía
  `/api/recent-changes` con timestamp de modificación del filesystem)
- **Stats rápidas**: total docs, total módulos, último scan

**Cómo**: Modificar el endpoint `/` para renderizar `home.html` en lugar de redirigir
directamente. Los "recientes" son puramente client-side (localStorage). Los "modificados"
requieren que el watcher guarde timestamps.

**Archivos afectados**: `main.py`, `home.html`, `main.css`

---

## 🟡 Prioridad Media — Experiencia de lectura

### 5. Preferencias de lectura

**Por qué**: Docs técnicos densos se leen mejor con tipografía ajustada al monitor
y preferencia personal.

**Opciones**:
- Tamaño de fuente del prose (slider: 14px–20px)
- Ancho de línea: Compacto (660px) / Normal (780px) / Ancho (960px)
- Fuente prose: Sans (Inter actual) / Mono (JetBrains Mono — útil para docs muy técnicos)

**Cómo**: Un `<details>` o popover pequeño en la esquina superior derecha del doc.
Persiste en `localStorage`. Aplica modificando 2-3 CSS custom properties en `:root`.

**Archivos afectados**: `doc.html`, `base.html`, `main.css`

---

### 6. Vista Focus / Zen Mode

**Por qué**: Para leer un doc largo sin distracciones. Especialmente útil con docs
generados por LLMs que pueden ser densos.

**Cómo**: Toggle (tecla `F` o botón en toolbar) que:
- Oculta sidebar y TOC lateral
- Centra el contenido con márgenes amplios (max-width: 720px centrado)
- Aumenta font-size un paso
- Persiste en `localStorage`

**Archivos afectados**: `doc.html`, `main.css`

---

### 7. TOC con scroll tracking

**Por qué**: La TOC lateral existe pero no indica en qué sección estás mientras scrolleas.
Para docs largos de arquitectura UE esto es valioso.

**Cómo**: `IntersectionObserver` en JS que observa los headings del doc y añade clase
`active` al ítem de TOC correspondiente. ~20 líneas de JS.

**Archivos afectados**: `doc.html`, `main.css`

---

### 8. Notificación "Documento actualizado"

**Por qué**: Cuando trabajas con un LLM que modifica el MD en disco, quieres saber
que el contenido cambió mientras lo estás leyendo. El watcher ya detecta esto.

**Cómo**:
- Polling ligero cada 5s desde el frontend a un endpoint `/api/doc-version/{doc_id}`
  que devuelve el `content_hash` actual del doc
- Si el hash cambió desde que se cargó la página: mostrar un toast no intrusivo
  "Documento actualizado — Recargar" con botón
- O usar SSE (Server-Sent Events) para push desde el servidor sin polling

**Archivos afectados**: `main.py`, `doc.html`

---

## 🟢 Flujo específico LLM / Unreal Engine

### 9. Crossrefs para Documentación Oficial de UE

**Por qué**: Ya tienes `[[Class:...]]` y `[[BP:...]]`. Cerrar el ciclo con links a
`docs.unrealengine.com` y la API de Unreal directamente desde el MD.

**Nuevos tipos propuestos**:
- `[[UE:ClassName]]` → `https://dev.epicgames.com/documentation/en-us/unreal-engine/API/...`
- `[[UAPI:FVector]]` → link directo a la API reference de Unreal
- `[[UE5Doc:topic]]` → link a sección específica de la docs de UE5

El LLM puede empezar a generar estos crossrefs en el MD y automáticamente tendría
hipervínculos funcionales en tu viewer.

**Archivos afectados**: `renderer.py`

---

### 10. Etiquetas / Status de documentos

**Por qué**: Con flujos de LLM generas docs que pueden estar en distintos estados:
draft, revisado, deprecated, WIP.

**Cómo**: En el frontmatter YAML del MD (o en `module.manifest.json`):
```yaml
---
status: draft
tags: [physics, collision, ue5]
---
```
El renderer lee el frontmatter, muestra un badge de estado en el header del doc
y permite filtrar en el sidebar o búsqueda por tags.

**Archivos afectados**: `loader.py`, `renderer.py`, `doc.html`, `main.css`

---

### 11. Anotaciones personales por sección

**Por qué**: Leer docs técnicos y querer dejar una nota ("esto está desactualizado en
5.4", "ver también FCharacterMovementComponent") sin modificar el MD original.

**Cómo**: Almacenamiento en `localStorage` o en un `.pgxnotes.json` junto al MD.
- Botón discreto en cada `<h2>/<h3>` para añadir nota
- Las notas se muestran como callouts coloreados debajo del heading
- Exportables a MD como comentarios `<!-- nota: ... -->`

**Archivos afectados**: `doc.html`, `main.css`, posiblemente nuevo endpoint en `main.py`

---

## 🔵 A medio/largo plazo

### 12. Mermaid.js — Diagramas estándar

Tienes `pgxgraph` propio. Añadir soporte para Mermaid permitiría usar los diagramas
que generan directamente los LLMs (flowchart, sequence, classDiagram, gitGraph).
El render puede hacerse server-side con `node -e` o client-side con el script de Mermaid.

### 13. Export a PDF / Print mode

CSS `@media print` bien definido para exportar docs a PDF desde el browser.
Útil para compartir documentación con el equipo o archivar versiones.

### 14. Historial de navegación in-app

Botones atrás/adelante dentro de la app (independientes del historial del browser).
Útil cuando el browser borra el historial por bfcache o redirecciones.

### 15. Soporte multi-ventana / Split view

Dos paneles side-by-side. Útil para comparar docs o tener una referencia mientras
lees otra. Requiere refactor del layout. Alta complejidad, bajo ROI a corto plazo.

---

## Orden de implementación sugerido

| # | Feature | Esfuerzo | Impacto |
|---|---------|----------|---------|
| 1 | Syntax highlighting | Medio | Muy alto |
| 2 | Copy code button | Bajo | Alto |
| 3 | Quick Switcher Ctrl+P | Medio | Alto |
| 4 | TOC scroll tracking | Bajo | Medio-alto |
| 5 | Dashboard home | Medio | Medio |
| 6 | Doc updated toast | Bajo | Alto (flujo LLM) |
| 7 | UE crossrefs | Bajo | Alto (flujo UE) |
| 8 | Reading preferences | Bajo-Medio | Medio |
| 9 | Focus mode | Bajo | Medio |
| 10 | Tags / status badges | Medio | Medio |
