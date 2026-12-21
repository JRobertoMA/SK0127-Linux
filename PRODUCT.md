# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
Una sola persona: el dueño de las luces Skydimo SK0127 montadas alrededor de su monitor, en su escritorio con Linux (X11, Cinnamon). Deja la web abierta en una pestaña mientras trabaja o juega y cambia de modo de vez en cuando. La usa tanto de día como de noche; de noche el monitor y las propias luces son casi la única iluminación.

## Product Purpose
Controlar las luces desde la propia computadora: elegir un efecto que siga la música, que las luces tomen el color de la pantalla (Ambient) o un color fijo, y ajustar el brillo. El éxito es cambiar de modo en un instante sin interrumpir lo que se está haciendo, y saber de un vistazo qué está activo y si las luces están conectadas.

## Positioning
Proyecto propio que sustituye al software del fabricante en Linux. Lo que lo distingue: efectos de música que detectan el tempo y marcan cada pulso, Ambient con área personalizada y una superposición en pantalla para comprobar de dónde sale cada color, y detección automática de las luces aunque cambie el puerto.

## Operating Context
- Pestaña abierta junto a otras aplicaciones, en un monitor de 2560x1440. El servidor solo acepta conexiones locales por defecto; desde la red es opcional (`HOST=0.0.0.0`), así que puede abrirse en un teléfono.
- Lo más frecuente: cambiar entre los efectos de música, iniciar Ambient (pantalla completa, área personalizada, superposición) y elegir color fijo y brillo. La configuración (puerto, monitor, fuente de audio) y el registro se usan poco.
- Las luces pueden desconectarse y reconectarse; la web lo refleja en vivo y retoma el efecto.

## Capabilities and Constraints
- Modos: 9 efectos de música (VU Meter, Visualizer, Party, Star, Sync, Sine, Bubbles, Circles, Pulse), Ambient (monitor o área personalizada, con superposición opcional), color fijo y apagado.
- Brillo de 10 % a 100 %, aplicado al momento. El color cambia al momento en color fijo y en Pulse; con otro efecto, elegir un color pasa a color fijo.
- Estados que la interfaz debe mostrar: luces conectadas o desconectadas, sin conexión con el servidor, efecto activo (o apagado), área personalizada en uso, superposición activa, selección de área en curso.
- Interfaz en español. HTML, CSS y JavaScript sin framework, servidos por Express; estado por Socket.IO.
- No existe todavía el arranque automático.

## Brand Commitments
- Sin emojis en la interfaz (decisión del usuario).
- Nombre visible: Skydimo Web Control.

## Evidence on Hand
- La interfaz actual en `skydimo-web/public/` (index.html, style.css, app.js), con todas sus funciones.
- No hay logotipo, fotos ni recursos gráficos propios.

## Product Principles
- Cambiar de modo es la tarea principal: debe estar a un clic y visible sin buscar.
- El estado manda: qué está activo y si las luces responden se ve siempre.
- La configuración no estorba: se usa poco y puede quedar en segundo plano.
- Funcionar igual de bien de día y de noche, sin deslumbrar en una habitación a oscuras.
