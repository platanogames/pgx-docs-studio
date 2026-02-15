
---

# 6) Tipografía

## Texto principal
- Inter
- 400 / 500

## Código
- JetBrains Mono
- 13–14px
- Ligero letter-spacing

---

# 7) Estilo para Diagramas

- SVG sin fondo
- Stroke neutro
- Nodos con borde 1.5px
- Fuente monospace ligera
- Padding interno

Opcional:
- CSS que homogeneice stroke y font de SVG generados

---

# 8) Microinteracciones (limitadas)

Permitido:
- Fade en carga de contenido
- Hover suave en sidebar
- Smooth scroll anchors

No permitido:
- Animaciones pesadas
- Transiciones largas
- Efectos innecesarios

---

# 9) Performance Visual

Reglas:
- No recargar página completa para navegar docs
- Usar HTMX para actualizar solo panel content
- Cache HTML renderizado por DocId
- Lazy load imágenes grandes

---

# 10) Export Visual

Cuando se exporte como estático:
- CSS embebido
- SVG embebidos
- No dependencias externas
- Todo offline

---

# 11) Librerías Finales (Resumen Ejecutivo)

Backend:
- FastAPI
- Jinja2
- markdown-it-py
- bleach
- watchdog
- graphviz
- sqlite3 (FTS)

Frontend:
- TailwindCSS
- HTMX
- Shiki
- (Opcional) Alpine.js para pequeños estados UI

---

# 12) Restricciones Visuales

- No usar Bootstrap
- No usar librerías pesadas SPA
- No usar CDN obligatoria (debe funcionar offline)
- No usar Google Fonts externo (descargar localmente)

---

# 13) Objetivo Visual Final

La app debe parecer:

> Un IDE de documentación profesional para arquitecturas complejas.

No:
- Un blog
- Un wiki genérico
- Un viewer markdown simple

---

# 14) Criterios de Aceptación Visual (DoD UI)

- Sidebar clara y usable con 1000+ docs
- Código legible sin fatiga
- Diagramas se ven nítidos
- Dark mode perfecto
- Sin layout shifts
- Scroll suave
- Search usable con teclado

---

FIN
