# 🎨 Skydimo Web Control

Interfaz web para controlar las luces LED Skydimo en Linux con Node.js y Python.

## ✨ Características

- 🌐 **Interfaz web moderna y responsive** - Controla desde cualquier navegador
- 🎵 **9 efectos de audio reactivos** - VU Meter, Visualizer, Party, Star, Sync, Sine, Bubbles, Circles, Pulse
- 🖥️ **Modo Ambient mejorado** - Sincronización con pantalla completa o área personalizada
- 🎨 **Control maestro de color y brillo** - Afecta al efecto activo en tiempo real
- ⚙️ **Configuración dinámica** - Selecciona puerto USB, monitor y fuente de audio desde la interfaz
- 🔄 **WebSocket en tiempo real** - Actualizaciones instantáneas del estado
- 🚀 **Auto-inicio con systemd** - Se inicia automáticamente con el SO
- 🔒 **Solo local** - Por defecto solo acepta conexiones desde la propia computadora
- 🔌 **Detección de las luces** - Las encuentra por su respuesta, aunque cambie el número de puerto

## 📋 Requisitos Previos

### Software necesario:
- **Node.js** (v14 o superior) y npm
- **Python 3** con los siguientes paquetes:
  - `pyserial`
  - `numpy`
  - `mss`
  - `pillow`

### Hardware:
- Luces Skydimo SK0127 conectadas por USB
- Chip CH340 (VID=0x1a86, PID=0x7523)

## 🚀 Instalación

### 1. Instalar Node.js (si no lo tienes):
```bash
sudo apt update
sudo apt install nodejs npm
```

### 2. Dependencias de Python

No hay que instalarlas a mano: el instalador (paso 4) crea el entorno `.venv` en la raíz del proyecto con las versiones de `requirements.txt`. El servidor lo usa directamente, sin activarlo.

### 3. Instalar herramientas para selección de área (opcional):
```bash
cd skydimo-web
./install-tools.sh
```

Esto instalará `slop`, `scrot` o `xdotool` para poder usar la función de área personalizada.

### 4. Ejecutar el instalador principal:
```bash
./install.sh
```

## 🎮 Uso

### Iniciar manualmente:
```bash
cd skydimo-web
npm start
```

Luego abre en tu navegador: **http://localhost:3000**

### Iniciar como servicio (auto-inicio):
```bash
sudo systemctl start skydimo-web
```

### Ver estado del servicio:
```bash
sudo systemctl status skydimo-web
```

### Ver logs en tiempo real:
```bash
sudo journalctl -u skydimo-web -f
```

### Detener el servicio:
```bash
sudo systemctl stop skydimo-web
```

### Desactivar auto-inicio:
```bash
sudo systemctl disable skydimo-web
```

## 🌐 Acceso desde otros dispositivos

Por defecto el servidor solo escucha en `127.0.0.1`. Para controlarlo desde el celular u otro equipo de tu red, inícialo así y abre `http://TU_IP:3000` (la IP sale de `hostname -I`):

```bash
HOST=0.0.0.0 npm start
```

No hay contraseña: cualquiera en esa red podrá controlar las luces. Con `PORT=8080 npm start` cambias el puerto.

## 🎨 Efectos Disponibles

### Efectos de Audio Reactivos:
1. **VU Meter** - Medidor de nivel clásico (verde → amarillo → rojo)
2. **Visualizer** - Espectro de frecuencias con colores arcoíris
3. **Party** - Colores aleatorios que cambian con los beats
4. **Star** - Estrella que pulsa desde el centro
5. **Sync** - Bajos/Medios/Agudos separados (RGB)
6. **Sine** - Onda sinusoidal que se mueve
7. **Bubbles** - Burbujas que aparecen con el ritmo
8. **Circles** - Círculos concéntricos que se expanden
9. **Pulse** - Color fijo que pulsa con los bajos

### Modos Ambient (Sincronización con Pantalla):
- **Iniciar Ambient** - Captura el monitor seleccionado en la configuración
- **Área Personalizada** - Selecciona visualmente el área específica a capturar (ideal para videos sin barras negras)

> **Nota:** Usa el selector de "Monitor" en la sección de Configuración para elegir qué pantalla capturar.

### Otros Modos:
- **Color Estático** - Establece un color fijo con selector RGB

## ⚙️ Configuración

La interfaz incluye una sección de configuración con tres selectores:

### Puerto USB
Selecciona el puerto serial donde están conectadas las luces Skydimo. El sistema detecta automáticamente todos los puertos USB disponibles y selecciona `/dev/ttyUSB0` por defecto si está disponible.

### Monitor
Selecciona qué monitor capturar para el modo Ambient. El sistema detecta automáticamente todos los monitores conectados y muestra su resolución.

### Fuente de Audio
Selecciona la fuente de audio para los efectos reactivos. El sistema detecta automáticamente todas las fuentes de PulseAudio disponibles (monitores de tarjetas de sonido).

> **Auto-selección:** Al iniciar el servidor, automáticamente selecciona:
> - Puerto USB: `/dev/ttyUSB0` si está disponible, o el primer puerto detectado
> - Monitor: Monitor primario (ID 1)
> - Audio: Primera fuente de monitor de audio disponible

## 🎛️ Control Maestro

### Brillo
El control de brillo afecta al efecto activo en tiempo real. Si cambias el brillo mientras un efecto está corriendo, el efecto se reinicia con el nuevo nivel de brillo.

### Color
El selector de color y los presets afectan a:
- Modo de color estático
- Efecto "Pulse" (color base que pulsa con los bajos)

> **Nota:** El control de color NO afecta a los efectos de audio que usan múltiples colores (VU Meter, Visualizer, Party, etc.) ni al modo Ambient.

## 🔧 API REST

El servidor expone los siguientes endpoints:

### GET `/api/status`
Obtiene el estado actual de las luces.

**Respuesta:**
```json
{
  "effect": "effect_1",
  "lightsOn": true,
  "brightness": 1.0,
  "color": { "r": 255, "g": 0, "b": 0 }
}
```

### POST `/api/lights/off`
Apaga las luces.

### POST `/api/lights/color`
Establece un color estático.

**Body:**
```json
{
  "r": 255,
  "g": 0,
  "b": 0
}
```

### POST `/api/lights/brightness`
Ajusta el brillo.

**Body:**
```json
{
  "value": 0.8
}
```

### POST `/api/effects/audio/:effectId`
Inicia un efecto de audio (ID: 1-9).

**Ejemplo:**
```bash
curl -X POST http://localhost:3000/api/effects/audio/1
```

### POST `/api/effects/ambient/primary`
Inicia el modo ambient con el monitor seleccionado en la configuración.

**Body (opcional):**
```json
{
  "monitor": 1
}
```

### POST `/api/effects/ambient/custom`
Inicia el modo ambient con selección visual de área. Abre una herramienta de selección interactiva.

### POST `/api/effects/stop`
Detiene el efecto actual y apaga las luces.

### Configuración

#### GET `/api/ports`
Obtiene la lista de puertos USB disponibles.

**Respuesta:**
```json
[
  {
    "device": "/dev/ttyUSB0",
    "description": "USB Serial"
  }
]
```

#### GET `/api/monitors`
Obtiene la lista de monitores disponibles.

**Respuesta:**
```json
[
  {
    "id": 1,
    "name": "Monitor 1",
    "width": 1920,
    "height": 1080
  }
]
```

#### GET `/api/audio-sources`
Obtiene la lista de fuentes de audio PulseAudio.

**Respuesta:**
```json
[
  {
    "name": "alsa_output.pci-0000_00_1f.3.analog-stereo.monitor",
    "description": "Monitor of Built-in Audio Analog Stereo"
  }
]
```

#### POST `/api/config/port`
Cambia el puerto USB seleccionado.

**Body:**
```json
{
  "port": "/dev/ttyUSB0"
}
```

#### POST `/api/config/monitor`
Cambia el monitor seleccionado.

**Body:**
```json
{
  "monitor": 1
}
```

#### POST `/api/config/audio-source`
Cambia la fuente de audio seleccionada.

**Body:**
```json
{
  "source": "alsa_output.pci-0000_00_1f.3.analog-stereo.monitor"
}
```

## 📁 Estructura del Proyecto

```
skydimo-web/
├── src/
│   └── server.js                # Servidor Node.js con Express + WebSocket
├── public/
│   ├── index.html               # Interfaz web responsive
│   ├── style.css                # Estilos modernos (dark theme)
│   └── app.js                   # Lógica del cliente + WebSocket
├── skydimo_controller.py        # Script Python unificado con todos los efectos
├── select_screen_area.py        # Herramienta de selección de área (ambient custom)
├── package.json                 # Dependencias de Node.js
├── skydimo-web.service          # Servicio systemd para auto-inicio
├── install.sh                   # Script de instalación principal
├── install-tools.sh             # Instalador de herramientas de selección (slop/scrot)
├── CHANGELOG.md                 # Historial de cambios
└── README.md                    # Este archivo
```

### Arquitectura

El proyecto usa una **arquitectura unificada**:

1. **server.js** - Backend Node.js que:
   - Sirve la interfaz web estática
   - Expone API REST para control de luces
   - Maneja WebSocket para actualizaciones en tiempo real
   - Ejecuta `skydimo_controller.py` con parámetros CLI

2. **skydimo_controller.py** - Script Python único que:
   - Contiene todos los efectos (audio + ambient + estático)
   - NO usa interacción por consola
   - Acepta parámetros CLI para configuración
   - Gestiona comunicación serial con las luces

3. **Interfaz Web** - Frontend moderno que:
   - Muestra controles para todos los efectos
   - Permite configurar puerto USB, monitor y audio
   - Actualiza estado en tiempo real via WebSocket
   - Control maestro de brillo y color

## 🐛 Solución de Problemas

### Los selectores muestran "Cargando..." indefinidamente:
El servidor no puede ejecutar el controlador de Python. Vuelve a preparar el entorno:
```bash
./install.sh
```

### Las luces no se encienden:
1. Verifica que las luces estén conectadas:
```bash
ls /dev/ttyUSB*
```

2. Verifica permisos del puerto USB:
```bash
sudo usermod -a -G dialout $USER
# Cierra sesión y vuelve a entrar
```

3. Asegúrate de que pyserial esté instalado:
```bash
../.venv/bin/python -c "import serial; print('pyserial OK')"
```

### El servicio no inicia:
```bash
sudo journalctl -u skydimo-web -n 50 --no-pager
```

### No puedo acceder desde otro dispositivo:
1. Inicia el servidor con `HOST=0.0.0.0 npm start`
2. Verifica que el firewall permita el puerto 3000: `sudo ufw allow 3000`
3. Asegúrate de estar en la misma red WiFi

### Los efectos de audio no funcionan:
1. Verifica que PulseAudio esté corriendo:
```bash
pactl list sources short
```

2. Asegúrate de tener audio reproduciéndose

## 📝 Licencia

MIT

## 👨‍💻 Autor

Creado para controlar luces Skydimo SK0127 en Linux.
