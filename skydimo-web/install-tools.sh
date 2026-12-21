#!/bin/bash

# Script para instalar herramientas necesarias para selección de área

echo "======================================================================"
echo "INSTALACIÓN DE HERRAMIENTAS DE SELECCIÓN DE ÁREA"
echo "======================================================================"

echo ""
echo "Para la selección de área personalizada, necesitas una de estas herramientas:"
echo ""
echo "1. slop (Recomendado) - Selector visual muy preciso"
echo "2. scrot - Capturador de pantalla con selección"
echo "3. xdotool - Herramienta básica para click del mouse"
echo ""

# Verificar qué está instalado
echo "Verificando herramientas instaladas:"

if command -v slop &> /dev/null; then
    echo "  ✓ slop está instalado"
    SLOP_INSTALLED=true
else
    echo "  ✗ slop NO está instalado"
    SLOP_INSTALLED=false
fi

if command -v scrot &> /dev/null; then
    echo "  ✓ scrot está instalado"
    SCROT_INSTALLED=true
else
    echo "  ✗ scrot NO está instalado"
    SCROT_INSTALLED=false
fi

if command -v xdotool &> /dev/null; then
    echo "  ✓ xdotool está instalado"
    XDOTOOL_INSTALLED=true
else
    echo "  ✗ xdotool NO está instalado"
    XDOTOOL_INSTALLED=false
fi

echo ""

# Si ya tiene slop, no necesita instalar nada más
if [ "$SLOP_INSTALLED" = true ]; then
    echo "✓ Ya tienes slop instalado. Estás listo!"
    exit 0
fi

# Preguntar si desea instalar
echo "¿Deseas instalar las herramientas faltantes? (s/n)"
read -r install_choice

if [ "$install_choice" != "s" ] && [ "$install_choice" != "S" ]; then
    echo "Instalación cancelada."
    exit 0
fi

echo ""
echo "Instalando herramientas..."

# Instalar slop (primera opción)
if [ "$SLOP_INSTALLED" = false ]; then
    echo "Instalando slop..."
    sudo apt update
    sudo apt install -y slop
fi

# Instalar scrot como backup
if [ "$SCROT_INSTALLED" = false ]; then
    echo "Instalando scrot..."
    sudo apt install -y scrot
fi

# Instalar xdotool como último recurso
if [ "$XDOTOOL_INSTALLED" = false ]; then
    echo "Instalando xdotool..."
    sudo apt install -y xdotool
fi

echo ""
echo "======================================================================"
echo "✓ INSTALACIÓN COMPLETADA"
echo "======================================================================"
echo ""
echo "Herramientas instaladas:"
command -v slop &> /dev/null && echo "  ✓ slop"
command -v scrot &> /dev/null && echo "  ✓ scrot"
command -v xdotool &> /dev/null && echo "  ✓ xdotool"
echo ""
echo "Ya puedes usar la selección de área personalizada en la interfaz web."
echo ""
