# Changelog - Skydimo Web Control

## Mejoras del Modo Ambient

### ✨ Nuevas funcionalidades

**3 Modos de captura de pantalla:**

1. **Monitor Primario** 🖥️
   - Captura el monitor principal completo
   - Ideal para setup de un solo monitor
   - Opción por defecto más rápida

2. **Todos los Monitores** 🖥️🖥️
   - Captura todos los monitores combinados
   - Perfecto para setups multi-monitor
   - Sincroniza luces con todo el escritorio

3. **Área Personalizada** ✂️
   - **Selección visual interactiva** usando el mouse
   - Ideal para películas (sin capturar barras negras)
   - Perfecto para ventanas específicas
   - Muestra las coordenadas del área seleccionada

### 🔧 Archivos nuevos creados:

- `ambient_monitor_headless.py` - Script ambient sin interfaz, controlado por parámetros
- `select_screen_area.py` - Herramienta de selección visual de área
- `install-tools.sh` - Instalador de herramientas de selección (slop/scrot/xdotool)

### 🎨 Cambios en la interfaz web:

- **Botones separados** para cada modo ambient
- **Indicador visual** del área personalizada seleccionada
- **Feedback en tiempo real** durante la selección de área
- **Resaltado del botón activo** para saber qué modo está corriendo

### 🚀 Mejoras en la API:

**Nuevos endpoints:**
- `POST /api/effects/ambient/primary` - Modo monitor primario
- `POST /api/effects/ambient/all` - Modo todos los monitores
- `POST /api/effects/ambient/custom` - Modo área personalizada (con selector)

**Eliminado:**
- `POST /api/effects/ambient` (reemplazado por los 3 endpoints específicos)

### 📝 Herramientas de selección soportadas:

1. **slop** (Recomendado)
   - Selector visual más preciso
   - Muestra el área mientras arrastras
   - `sudo apt install slop`

2. **scrot** (Alternativa)
   - Capturador de pantalla con selección
   - `sudo apt install scrot`

3. **xdotool** (Fallback)
   - Método manual con clics del mouse
   - `sudo apt install xdotool`

### 💡 Uso desde la interfaz web:

1. **Monitor Primario**: Click en botón → Inicia inmediatamente
2. **Todos los Monitores**: Click en botón → Inicia inmediatamente
3. **Área Personalizada**:
   - Click en botón
   - Aparece selector en pantalla
   - Arrastra para seleccionar área
   - Se guarda y muestra la configuración
   - Inicia sincronización con esa área

### 🔄 Compatibilidad:

- El script original `ambient_monitor_linux.py` sigue funcionando independientemente
- La nueva versión headless es solo para uso desde la web
- Ambas versiones comparten la misma lógica de captura

---

## Instalación de las nuevas herramientas:

```bash
cd skydimo-web
./install-tools.sh  # Instala slop/scrot/xdotool
```

Luego reinicia el servidor web:
```bash
npm start
```

¡Y listo! Ya puedes usar los 3 modos de ambient desde la interfaz web 🎉
