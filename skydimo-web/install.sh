#!/bin/bash

# Script de instalación de Skydimo Web Control

set -e

echo "======================================================================"
echo "INSTALACIÓN DE SKYDIMO WEB CONTROL"
echo "======================================================================"

# Verificar que estamos en el directorio correcto
if [ ! -f "package.json" ]; then
    echo "Error: Ejecuta este script desde el directorio skydimo-web"
    exit 1
fi

# 1. Instalar dependencias de Node.js
echo ""
echo "1️⃣  Instalando dependencias de Node.js..."
if ! command -v npm &> /dev/null; then
    echo "❌ npm no está instalado. Instala Node.js primero:"
    echo "   sudo apt install nodejs npm"
    exit 1
fi

npm install

# 2. Verificar Python y dependencias
echo ""
echo "2️⃣  Verificando dependencias de Python..."
if ! command -v python3 &> /dev/null; then
    echo "❌ Python3 no está instalado"
    exit 1
fi

# Verificar si pip3 está instalado
if ! command -v pip3 &> /dev/null; then
    echo "❌ pip3 no está instalado. Instálalo con:"
    echo "   sudo apt install python3-pip"
    exit 1
fi

# Lista de dependencias requeridas
PYTHON_DEPS=("serial:pyserial" "numpy:numpy" "mss:mss" "PIL:pillow")
MISSING_DEPS=()

# Verificar cada dependencia
for dep in "${PYTHON_DEPS[@]}"; do
    IFS=':' read -r module package <<< "$dep"
    if ! python3 -c "import $module" 2>/dev/null; then
        MISSING_DEPS+=("$package")
    fi
done

# Si faltan dependencias, ofrecer instalarlas
if [ ${#MISSING_DEPS[@]} -gt 0 ]; then
    echo "⚠️  Faltan las siguientes dependencias de Python:"
    for pkg in "${MISSING_DEPS[@]}"; do
        echo "   - $pkg"
    done
    echo ""
    echo "¿Deseas instalarlas automáticamente? (s/n)"
    read -r install_deps

    if [ "$install_deps" = "s" ] || [ "$install_deps" = "S" ]; then
        echo "Instalando dependencias..."
        pip3 install "${MISSING_DEPS[@]}"
        echo "✓ Dependencias instaladas"
    else
        echo "❌ Instala las dependencias manualmente con:"
        echo "   pip3 install ${MISSING_DEPS[*]}"
        exit 1
    fi
fi

echo "✓ Todas las dependencias de Python están instaladas"

# 3. Configurar servicio systemd
echo ""
echo "3️⃣  ¿Deseas instalar el servicio systemd para auto-inicio? (s/n)"
read -r install_service

if [ "$install_service" = "s" ] || [ "$install_service" = "S" ]; then
    echo "Instalando servicio systemd..."

    sudo cp skydimo-web.service /etc/systemd/system/
    sudo systemctl daemon-reload
    sudo systemctl enable skydimo-web.service

    echo "✓ Servicio instalado"
    echo ""
    echo "Comandos útiles:"
    echo "  sudo systemctl start skydimo-web    # Iniciar servicio"
    echo "  sudo systemctl stop skydimo-web     # Detener servicio"
    echo "  sudo systemctl status skydimo-web   # Ver estado"
    echo "  sudo journalctl -u skydimo-web -f   # Ver logs en tiempo real"
    echo ""
    echo "¿Deseas iniciar el servicio ahora? (s/n)"
    read -r start_now

    if [ "$start_now" = "s" ] || [ "$start_now" = "S" ]; then
        sudo systemctl start skydimo-web
        sleep 2
        sudo systemctl status skydimo-web --no-pager
    fi
fi

echo ""
echo "======================================================================"
echo "✓ INSTALACIÓN COMPLETADA"
echo "======================================================================"
echo ""
echo "Para iniciar manualmente (sin servicio):"
echo "  npm start"
echo ""
echo "Luego abre en tu navegador:"
echo "  http://localhost:3000"
echo ""
echo "Para acceder desde otro dispositivo en la misma red:"
echo "  http://$(hostname -I | awk '{print $1}'):3000"
echo ""
echo "======================================================================"
