# Requisitos de Instalación - IMPORTANTE

## ⚠️ Antes de iniciar el servidor

El nuevo sistema unificado requiere que instales las dependencias de Python:

```bash
pip3 install pyserial numpy mss pillow
```

## 🚀 Inicio Rápido

```bash
# 1. Instalar dependencias Python
pip3 install pyserial numpy mss pillow

# 2. Instalar dependencias Node.js (si aún no lo hiciste)
npm install

# 3. Iniciar servidor
npm start
```

## 📋 Verificar instalación

Para verificar que todo esté correctamente instalado:

```bash
# Probar listado de puertos
cd skydimo-web
python3 skydimo_controller.py --list-ports

# Probar listado de monitores
python3 skydimo_controller.py --list-monitors

# Probar listado de fuentes de audio
python3 skydimo_controller.py --list-audio
```

Si alguno de estos comandos falla, revisa que tengas instaladas todas las dependencias de Python.

## 🔧 Cambios principales

- **Script unificado**: Todos los efectos ahora están en `skydimo_controller.py`
- **Sin consola**: No hay más selecciones interactivas, todo se controla desde la web
- **Selectores**: Puerto USB, Monitor y Fuente de audio se seleccionan desde la interfaz
- **Control maestro**: El brillo y color afectan al efecto activo en tiempo real

## 📝 Auto-selección

Al iniciar el servidor, automáticamente selecciona:
- Primer puerto USB disponible (preferencia a /dev/ttyUSB0)
- Monitor primario (ID 1)
- Primera fuente de audio de monitor disponible
