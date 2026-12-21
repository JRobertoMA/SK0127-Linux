---
version: 1
slug: "skydimo-web-public-index-html"
primary_target: "skydimo-web/public/index.html"
related_targets: []
---

# Panel de control (skydimo-web/public)

- **Alcance:** rediseño completo de index.html, style.css y app.js; mismo comportamiento y API.
- **Modo:** Operate.
- **Usuario y tarea:** una persona con la pestaña abierta mientras trabaja o juega; cambia entre efectos de música, Ambient y color fijo, y ajusta el brillo. Configuración y registro, poco.
- **Restricciones:** sin emojis ni glifos Unicode como iconos; español; sin framework; los ids que usa el servidor por Socket.IO no cambian de significado.
- **Referencias de acabado (elegidas por el usuario):** Ajustes de GNOME o Cinnamon, app de Philips Hue.

## Direction contract

- **THESIS:** El estándar de la categoría, hecho con oficio: un panel de ajustes como los del escritorio Linux, con la inmediatez de una app de luces. Rechaza el panel «gamer» con degradados morados, emojis y tarjetas brillantes.
- **OWN-WORLD:** Superficies neutras del sistema en claro u oscuro según `prefers-color-scheme`, listas agrupadas con bordes finos, un acento azul para acción y selección, verde, ámbar y rojo solo para estados. Tipografía del sistema, iconos SVG de trazo uniforme solo en la navegación.
- **STORY:** Ve al instante si las luces están conectadas y qué está activo; cambia de modo con un clic; ajusta el brillo sin buscar; la configuración y el registro quedan a un lado.
- **FIRST VIEWPORT:** Barra lateral con Música, Ambient, Color fijo, Configuración y Registro. Arriba del contenido, una franja fija con el estado de conexión, el modo activo, el interruptor de las luces y el brillo. Debajo, la vista elegida: en Música, nueve tarjetas con nombre y una línea de lo que hacen; la activa en azul.
- **FORM:** Canon de la categoría elegido por el usuario («Lo de siempre») frente a la tirada; seed:d860cf3a0be0fd37.
- **FINISH:** "unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance"
