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

# 2. Crear el entorno de Python del proyecto (.venv en la raíz)
echo ""
echo "2️⃣  Preparando el entorno de Python..."
if ! command -v python3 &> /dev/null; then
    echo "❌ Python3 no está instalado"
    exit 1
fi

ROOT="$(cd .. && pwd)"
VENV="$ROOT/.venv"

if [ ! -x "$VENV/bin/python" ]; then
    if ! python3 -m venv "$VENV"; then
        echo "❌ No se pudo crear el entorno. Instala el módulo venv:"
        echo "   sudo apt install python3-venv"
        exit 1
    fi
fi

"$VENV/bin/python" -m pip install -r "$ROOT/requirements.txt"
echo "✓ Entorno listo en $VENV"

echo ""
echo "======================================================================"
echo "✓ INSTALACIÓN COMPLETADA"
echo "======================================================================"
echo ""
echo "Para iniciar:"
echo "  npm start"
echo ""
echo "Luego abre en tu navegador:"
echo "  http://localhost:3000"
echo ""
echo "======================================================================"
