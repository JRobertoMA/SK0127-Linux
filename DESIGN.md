---
name: Skydimo Web Control
description: Panel de ajustes local para las luces Skydimo SK0127, al estilo de los ajustes del escritorio Linux.
colors:
  canvas: "#f6f6f7"
  sidebar: "#ebebed"
  surface: "#ffffff"
  surface-hover: "#f1f1f3"
  hairline: "#dcdce0"
  ink: "#1f1f23"
  ink-muted: "#5c5c66"
  selection-blue: "#2f6fd1"
  selection-blue-hover: "#245dba"
  selection-blue-soft: "#e3ecfa"
  selection-blue-fill: "#2f6fd1"
  on-blue: "#ffffff"
  connected-green: "#1d8a4c"
  no-lights-amber: "#b7791f"
  no-lights-amber-soft: "#fbf1df"
  no-server-red: "#c42b2b"
  no-server-red-soft: "#fbe9e9"
  canvas-night: "#1d1d20"
  sidebar-night: "#26262a"
  surface-night: "#2b2b30"
  surface-hover-night: "#35353b"
  hairline-night: "#3b3b42"
  ink-night: "#ececef"
  ink-muted-night: "#a3a3ad"
  selection-blue-night: "#5b9bf0"
  selection-blue-hover-night: "#74abf3"
  selection-blue-soft-night: "#283a55"
  selection-blue-fill-night: "#2a5ea8"
  on-blue-night: "#10151d"
  connected-green-night: "#4cc782"
  no-lights-amber-night: "#e2b04a"
  no-lights-amber-soft-night: "#3d3220"
  no-server-red-night: "#ef6b6b"
  no-server-red-soft-night: "#4a2626"
typography:
  headline:
    fontFamily: "system-ui, -apple-system, 'Segoe UI', 'Noto Sans', Ubuntu, Cantarell, sans-serif"
    fontSize: "1.6rem"
    fontWeight: 700
    lineHeight: 1.45
    letterSpacing: "-0.01em"
  title:
    fontFamily: "system-ui, -apple-system, 'Segoe UI', 'Noto Sans', Ubuntu, Cantarell, sans-serif"
    fontSize: "1.2rem"
    fontWeight: 600
    lineHeight: 1.45
  title-small:
    fontFamily: "system-ui, -apple-system, 'Segoe UI', 'Noto Sans', Ubuntu, Cantarell, sans-serif"
    fontSize: "1.07rem"
    fontWeight: 600
    lineHeight: 1.45
  body:
    fontFamily: "system-ui, -apple-system, 'Segoe UI', 'Noto Sans', Ubuntu, Cantarell, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.45
  label:
    fontFamily: "system-ui, -apple-system, 'Segoe UI', 'Noto Sans', Ubuntu, Cantarell, sans-serif"
    fontSize: "0.93rem"
    fontWeight: 400
    lineHeight: 1.45
  mono:
    fontFamily: "ui-monospace, 'DejaVu Sans Mono', 'Noto Sans Mono', monospace"
    fontSize: "0.87rem"
    fontWeight: 400
    lineHeight: 1.45
rounded:
  small: "7px"
  base: "10px"
  pill: "999px"
spacing:
  hair: "2px"
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "18px"
  xl: "24px"
  xxl: "32px"
  gutter: "40px"
components:
  nav-item:
    textColor: "{colors.ink-muted}"
    rounded: "{rounded.small}"
    padding: "9px 10px"
  nav-item-hover:
    backgroundColor: "{colors.surface-hover}"
    textColor: "{colors.ink}"
  nav-item-selected:
    backgroundColor: "{colors.selection-blue-soft}"
    textColor: "{colors.ink}"
  tile:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.base}"
    padding: "16px 18px"
    height: "96px"
  tile-hover:
    backgroundColor: "{colors.surface-hover}"
  tile-active:
    backgroundColor: "{colors.selection-blue-fill}"
    textColor: "{colors.on-blue}"
  button:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.small}"
    padding: "8px 18px"
  button-primary:
    backgroundColor: "{colors.selection-blue}"
    textColor: "{colors.on-blue}"
    rounded: "{rounded.small}"
    padding: "8px 18px"
  button-primary-hover:
    backgroundColor: "{colors.selection-blue-hover}"
  group:
    backgroundColor: "{colors.surface}"
    rounded: "{rounded.base}"
  row:
    padding: "14px 18px"
    height: "64px"
  select:
    backgroundColor: "{colors.canvas}"
    rounded: "{rounded.small}"
    padding: "8px 32px 8px 12px"
  swatch:
    backgroundColor: "{colors.surface}"
    rounded: "{rounded.base}"
    padding: "14px 8px 12px"
    typography: "{typography.label}"
  switch-track:
    backgroundColor: "{colors.hairline}"
    rounded: "{rounded.pill}"
    width: "44px"
    height: "24px"
  switch-track-on:
    backgroundColor: "{colors.selection-blue}"
  status-bar:
    backgroundColor: "{colors.canvas}"
    padding: "18px 0"
  status-bar-no-lights:
    backgroundColor: "{colors.no-lights-amber-soft}"
    rounded: "{rounded.base}"
    padding: "14px 18px"
  status-bar-no-server:
    backgroundColor: "{colors.no-server-red-soft}"
    rounded: "{rounded.base}"
    padding: "14px 18px"
---

# Design System: Skydimo Web Control

## Overview
**Creative North Star: "El panel de ajustes del escritorio"**

La interfaz se comporta como un panel más de los Ajustes de GNOME o Cinnamon, con la inmediatez de una app de luces como Philips Hue. Superficies neutras del sistema, en claro u oscuro según `prefers-color-scheme`; listas agrupadas con bordes finos; un solo acento azul que marca lo que está elegido. Nada compite con el estado: la franja superior dice siempre si las luces responden, qué está activo y a qué brillo.

El panel tiene que funcionar igual de noche, cuando el monitor y las propias luces son casi la única iluminación. Por eso el modo oscuro rebaja el relleno de la tarjeta activa a un azul más profundo y nada brilla más de lo necesario. Se rechaza el panel «gamer»: degradados morados, emojis, tarjetas brillantes y colores de estado usados como decoración.

**Key Characteristics:**
- Tipografía del sistema y superficies neutras, sin marca propia.
- Un acento azul solo para selección y acción principal.
- Verde, ámbar y rojo reservados a los estados de conexión.
- Iconos SVG de trazo uniforme solo en la navegación; ningún emoji en ninguna parte.
- Franja de estado fija arriba del contenido, visible en todas las vistas.

## Colors
Neutros grises casi sin tinte, un azul de selección y tres colores de estado que solo aparecen cuando la conexión lo pide. Cada color tiene su par nocturno (sufijo `-night`), aplicado con `prefers-color-scheme: dark`.

### Primary
- **Azul de selección** (#2f6fd1; noche #5b9bf0): acción principal (`.button.primary`), interruptor encendido, anillo de foco, borde de la muestra de color elegida, icono de la sección activa, barra de brillo (`accent-color`).
- **Azul de relleno** (#2f6fd1; noche #2a5ea8): fondo de la tarjeta de efecto activa, con texto blanco. En oscuro es más profundo que el azul de selección para no deslumbrar.
- **Azul suave** (#e3ecfa; noche #283a55): fondo de la sección seleccionada en la navegación.

### Neutral
- **Lienzo** (#f6f6f7; noche #1d1d20): fondo de la página, de la franja de estado y de los desplegables.
- **Barra lateral** (#ebebed; noche #26262a): un escalón más oscuro que el lienzo, como la columna de los ajustes del sistema.
- **Superficie** (#ffffff; noche #2b2b30): tarjetas, grupos de filas, muestras, botones y registro.
- **Superficie al pasar** (#f1f1f3; noche #35353b): hover de tarjetas, muestras y navegación.
- **Línea fina** (#dcdce0; noche #3b3b42): todos los bordes de 1px, separadores de filas y pista del interruptor apagado.
- **Tinta** (#1f1f23; noche #ececef) y **tinta tenue** (#5c5c66; noche #a3a3ad): texto principal y texto secundario (descripciones, etiquetas, horas del registro).

### Estados
- **Verde conectado** (#1d8a4c; noche #4cc782): solo el punto de estado cuando las luces responden.
- **Ámbar sin luces** (#b7791f; noche #e2b04a) sobre **ámbar suave** (#fbf1df; noche #3d3220): servidor conectado pero sin luces; punto lleno y franja entera en ámbar.
- **Rojo sin servidor** (#c42b2b; noche #ef6b6b) sobre **rojo suave** (#fbe9e9; noche #4a2626): sin conexión con el servidor (punto hueco y franja entera en rojo), avisos de error (`.alert`) y líneas de error del registro.

### Named Rules
**The Un Solo Azul Rule.** El azul significa «elegido» o «acción principal». Si un elemento azul no está seleccionado ni es el botón principal, sobra.

**The Semáforo Reservado Rule.** Verde, ámbar y rojo solo describen la conexión (y el rojo, los errores). Nunca decoran, nunca marcan un efecto ni una categoría. Sin luces, la franja de estado entera se vuelve ámbar; sin servidor, roja; no basta con cambiar el punto.

**The Noche Tranquila Rule.** En oscuro, el relleno grande (la tarjeta activa) usa el azul profundo #2a5ea8, nunca el azul de selección claro. Las áreas grandes no brillan de noche.

## Typography
**Fuente del sistema:** `system-ui` con respaldo -apple-system, Segoe UI, Noto Sans, Ubuntu y Cantarell, para que el panel se lea como una aplicación más del escritorio. **Mono:** `ui-monospace` con respaldo DejaVu Sans Mono y Noto Sans Mono, solo para el registro y valores técnicos (puerto).

### Hierarchy
- **Headline** (700, 1.6rem, tracking -0.01em): título de cada vista («Efectos de música»).
- **Title** (600, 1.2rem): el modo activo en la franja de estado.
- **Title small** (600, 1.07rem): nombre de la app y nombre de cada tarjeta de efecto.
- **Body** (400, 15px base, interlineado 1.45): texto general; los títulos de fila usan peso 600. Párrafo de introducción (`.lead`) en tinta tenue, hasta 65ch.
- **Label** (400, 0.93rem): descripciones de tarjeta, subtítulos de fila, estado de conexión, etiqueta «Ahora», nombres de muestras.
- **Mono** (400, 0.87rem): líneas del registro, con horas en cifras tabulares.

Las cifras que cambian (brillo, horas) usan `font-variant-numeric: tabular-nums`.

## Layout
Rejilla de dos columnas: barra lateral fija de 220px (pegajosa, alto completo) y contenido de hasta 1080px centrado, con 40px de margen lateral y 48px abajo. La franja de estado es pegajosa arriba del contenido, con 18px de relleno vertical, 28px entre bloques y 32px de separación con la vista.

- **Tarjetas de efecto:** rejilla de 3 columnas con 12px de hueco; 2 columnas por debajo de 1000px. La variante ancha (Ambient) usa 2 columnas y pasa a 1 en pantallas estrechas.
- **Muestras de color:** `auto-fill` con mínimo 92px y 12px de hueco.
- **Grupos de filas:** separados 24px de lo anterior; filas de 64px mínimo con 14px × 18px de relleno y 24px entre texto y control.
- **Ritmo:** 2, 4, 8, 12, 18, 24, 32 y 40px.
- **Por debajo de 760px:** una sola columna; la barra lateral pasa arriba con borde inferior y la navegación se convierte en dos filas de pestañas de texto que se envuelven (sin iconos, 7px × 10px de relleno). El contenido baja a 16px de margen, la franja de estado se envuelve con el texto a ancho completo y los desplegables ocupan todo el ancho.

## Elevation & Depth
Casi plano, con capas tonales: lienzo, barra lateral y superficie se distinguen por el tono y por bordes de 1px. Tarjetas y grupos llevan una sombra ambiental mínima que solo despega la superficie del lienzo.

**Shadow Vocabulary:**
- **Ambiental** (`0 1px 2px rgba(20, 20, 30, 0.06), 0 2px 8px rgba(20, 20, 30, 0.04)`; noche `0 1px 2px rgba(0, 0, 0, 0.3)`): tarjetas de efecto y grupos de filas. Se retira en las tarjetas deshabilitadas.
- **Pomo del interruptor** (`0 1px 2px rgba(0, 0, 0, 0.3)`): solo el círculo blanco del interruptor.
- **Anillo interior** (`inset 0 0 0 1px` en azul de selección): muestra de color elegida, junto al borde azul, para doblar su grosor sin mover el contenido.

## Shapes
Dos radios y una píldora. Esquinas de 10px para contenedores (tarjetas, grupos, muestras, registro, franja de estado en alerta) y de 7px para controles (botones, desplegables, selector de color, elementos de navegación, aviso). El interruptor es una píldora completa y los indicadores (punto de estado, chip de color en vivo, círculo de cada muestra) son círculos. Todo borde es de 1px en la línea fina, salvo los estados que lo tiñen de azul, ámbar o rojo.

## Components
### Navegación
Columna de ajustes del sistema. Cada sección es un botón de pestaña con icono SVG de 18px (trazo 1.8, extremos redondeados, `currentColor`) y texto en tinta tenue; radio 7px, relleno 9px × 10px. Hover: superficie al pasar y tinta. Seleccionada: fondo azul suave, tinta, peso 600 e icono en azul. Bajo 760px: pestañas de texto sin icono en dos filas.

### Franja de estado
Componente firma. Contiene el estado de conexión (punto de 10px más texto), «Ahora» con el modo activo, el brillo (rango 10 a 100 % con valor tabular) y el interruptor de las luces. Punto hueco rojo: sin servidor; lleno ámbar: sin luces; lleno verde: conectadas. Sin luces o sin servidor la franja entera se enmarca con borde y fondo suave del estado (radio 10px, relleno 14px × 18px). En color fijo y en Pulse, un chip circular de 16px con el color en vivo (borde de línea fina) precede al nombre del modo.

### Tarjetas de efecto
Botón grande con nombre (title small) y una línea de descripción (label, tinta tenue). Superficie, borde fino, radio 10px, sombra ambiental, alto mínimo 96px, relleno 16px × 18px. Hover: superficie al pasar. Pulsada: `scale(0.98)`. Activa: relleno azul profundo con texto blanco, descripción incluida. Deshabilitada: opacidad 0.5 sin sombra. Arrancando (`aria-busy`): borde discontinuo azul a opacidad completa.

### Grupos de filas
Lista agrupada de ajustes: contenedor de superficie con borde fino, radio 10px y sombra ambiental; filas separadas por línea fina, título en 600 con subtítulo en label a la izquierda, valor o controles a la derecha.

### Botones
- **Secundario:** superficie, borde fino, peso 600, radio 7px, relleno 8px × 18px.
- **Principal:** fondo y borde azul de selección, texto sobre azul; hover en azul más oscuro.
- Foco en todos los controles: contorno de 2px en azul con 2px de separación.

### Interruptor
Pista de 44 × 24px en línea fina, azul al encender; pomo blanco de 18px con sombra que se desplaza 20px (180ms, `cubic-bezier(0.2, 0.8, 0.2, 1)`). Etiqueta en 600 a la derecha («Encendidas», «En espera» o «Apagadas»). Deshabilitado: opacidad 0.5.

### Muestras de color
Botón con círculo de 48px del color y su nombre debajo; superficie, borde fino, radio 10px. Elegida: borde y anillo interior azules, nombre en 600.

### Entradas
Desplegable con fondo de lienzo, borde fino (tinta tenue al pasar), radio 7px, hasta 360px o 45 % de la fila. Selector de color de 44 × 36px con el mismo borde y radio.

### Registro
Lista monoespaciada sobre superficie con borde fino y radio 10px, desplazable y con barra fina. Cada línea: hora tabular en tinta tenue y mensaje en tinta. Solo las líneas de error se tiñen de rojo; el resto es neutro.

## Do's and Don'ts
### Do:
- **Do** usar el azul de selección (#2f6fd1 / #5b9bf0) solo para lo elegido, el foco y la acción principal.
- **Do** rellenar la tarjeta activa con el azul profundo (#2a5ea8 en oscuro) y texto blanco.
- **Do** cambiar la franja de estado entera a ámbar sin luces y a roja sin servidor.
- **Do** mostrar el chip de color en vivo en la franja de estado en color fijo y en Pulse.
- **Do** dibujar los iconos de navegación como SVG de 24px de caja, trazo 1.8 y extremos redondeados.
- **Do** pasar la navegación a pestañas de texto en filas que se envuelven por debajo de 760px.
- **Do** respetar `prefers-reduced-motion` y mantener las transiciones en 150ms `ease-out`.

### Don't:
- **Don't** usar emojis ni glifos Unicode como iconos en ninguna parte de la interfaz.
- **Don't** poner iconos fuera de la navegación.
- **Don't** usar verde, ámbar o rojo para decorar, ni para distinguir efectos; el rojo solo marca la falta de servidor y los errores.
- **Don't** colorear las líneas normales del registro; solo los errores van en rojo.
- **Don't** usar degradados, brillos ni sombras marcadas; la profundidad es tonal y la sombra, ambiental.
- **Don't** rellenar áreas grandes con el azul claro de selección en modo oscuro.
