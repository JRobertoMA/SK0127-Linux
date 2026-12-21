const express = require('express');
const http = require('http');
const socketIo = require('socket.io');
const fs = require('fs');
const path = require('path');
const { promisify } = require('util');
const { spawn, execFile, execFileSync } = require('child_process');

const execFileAsync = promisify(execFile);

const app = express();
const server = http.createServer(app);
const io = socketIo(server);

// Configuración
const PORT = process.env.PORT || 3000;
// Solo esta computadora. Para abrirlo a la red local: HOST=0.0.0.0 npm start
const HOST = process.env.HOST || '127.0.0.1';
// Python del entorno del proyecto: no hace falta activarlo
const PYTHON = path.join(__dirname, '../../.venv/bin/python');
const CONTROLLER_SCRIPT = path.join(__dirname, '../skydimo_controller.py');

// Estado global
let currentEffect = null;
let currentProcess = null;
let pendingKill = false; // Flag para prevenir inicios concurrentes
let lightsOn = false;
let currentBrightness = 1.0;
let currentColor = { r: 255, g: 0, b: 0 };
let selectedPort = null; // null mientras las luces no estén conectadas
let selectedModel = null;
let selectedMonitor = 1;
let selectedAudioSource = null;

// Middleware
app.use(express.json());
app.use(express.static(path.join(__dirname, '../public')));

// ==================== FUNCIONES AUXILIARES ====================

/**
 * Ejecuta el script Python y retorna el resultado parseado
 */
function runPythonCommand(args) {
    try {
        const result = execFileSync(PYTHON, [CONTROLLER_SCRIPT, ...args], {
            encoding: 'utf8',
            timeout: 5000
        });
        return JSON.parse(result);
    } catch (error) {
        console.error('Error ejecutando comando Python:', error.message);
        return null;
    }
}

/**
 * Estado completo que reciben los clientes
 */
function getStatus() {
    return {
        effect: currentEffect,
        lightsOn: lightsOn,
        brightness: currentBrightness,
        color: currentColor,
        connected: selectedPort !== null,
        model: selectedModel,
        port: selectedPort,
        monitor: selectedMonitor,
        audioSource: selectedAudioSource
    };
}

function emitStatus() {
    io.emit('status', getStatus());
}

/**
 * Busca las luces y selecciona su puerto. Los puertos excluidos en config.json
 * no se consultan. Las llamadas simultáneas comparten la misma búsqueda, porque
 * dos procesos no pueden abrir el puerto a la vez.
 */
let portSearch = null;
function findSkydimoPort() {
    if (!portSearch) {
        portSearch = execFileAsync(PYTHON, [CONTROLLER_SCRIPT, '--find-port'], { timeout: 10000 })
            .then(({ stdout }) => JSON.parse(stdout))
            .catch((error) => {
                console.error('Error buscando las luces:', error.message);
                return null;
            })
            .then((found) => {
                if (found) {
                    selectedPort = found.device;
                    selectedModel = found.model;
                    console.log(`Luces ${found.model} encontradas en ${found.tty} (${found.device})`);
                    emitStatus();
                }
                return selectedPort;
            })
            .finally(() => { portSearch = null; });
    }
    return portSearch;
}

/**
 * Vigila el cable: avisa a los clientes si las luces se desconectan y las busca
 * cuando aparece un dispositivo serie nuevo
 */
let knownDevices = [];
let searchAttempts = 0;
function watchPort() {
    if (selectedPort && !fs.existsSync(selectedPort)) {
        console.log('Luces desconectadas');
        stopCurrentEffect();
        currentEffect = null;
        lightsOn = false;
        selectedPort = null;
        emitStatus();
    }

    const devices = fs.readdirSync('/dev').filter(name => /^tty(USB|ACM)/.test(name));
    if (devices.some(name => !knownDevices.includes(name))) {
        // Varios intentos: recién enchufado puede tardar en responder
        searchAttempts = 5;
    }
    knownDevices = devices;

    if (!selectedPort && !portSearch && searchAttempts > 0) {
        searchAttempts--;
        findSkydimoPort();
    }
}

/**
 * Middleware: comprueba que las luces siguen conectadas antes de iniciar un
 * efecto y, si no, las vuelve a buscar
 */
async function requirePort(req, res, next) {
    watchPort();
    if (selectedPort || await findSkydimoPort()) {
        return next();
    }

    res.status(503).json({ error: 'No se encontraron las luces. Revisa que estén conectadas al hub' });
}

/**
 * Detiene el efecto actual sin resetear el estado
 */
function stopCurrentEffect(resetState = false) {
    if (currentProcess) {
        console.log('Deteniendo efecto actual...');
        pendingKill = true;
        currentProcess.kill('SIGTERM');
        currentProcess = null;

        if (resetState) {
            currentEffect = null;
            lightsOn = false;
        }
        return true;
    }
    return false;
}

/**
 * Inicia un efecto con el script unificado
 */
function startEffect(mode, params = {}) {
    // Detener sin resetear estado (el nuevo efecto actualizará el estado)
    stopCurrentEffect(false);

    // Si hay un proceso siendo terminado, esperar un poco
    if (pendingKill) {
        console.log('⏳ Esperando que el proceso anterior termine...');
        setTimeout(() => {
            startEffectImmediate(mode, params);
        }, 150);
        return;
    }

    startEffectImmediate(mode, params);
}

/**
 * Inicia el efecto inmediatamente
 */
function startEffectImmediate(mode, params = {}) {
    if (!selectedPort) {
        // Las luces se desconectaron mientras terminaba el efecto anterior
        console.log('No se inicia el efecto: las luces no están conectadas');
        return;
    }

    const args = [
        '--port', selectedPort,
        '--brightness', currentBrightness.toString(),
        '--mode', mode
    ];

    // Agregar parámetros específicos del modo
    if (params.color) {
        args.push('--color-r', params.color.r.toString());
        args.push('--color-g', params.color.g.toString());
        args.push('--color-b', params.color.b.toString());
    }

    if (params.audioSource) {
        args.push('--audio-source', params.audioSource);
    }

    if (params.monitor !== undefined) {
        args.push('--monitor', params.monitor.toString());
    }

    if (params.area) {
        args.push('--area-left', params.area.left.toString());
        args.push('--area-top', params.area.top.toString());
        args.push('--area-width', params.area.width.toString());
        args.push('--area-height', params.area.height.toString());
    }

    console.log('Iniciando efecto:', mode, args);

    currentProcess = spawn(PYTHON, [CONTROLLER_SCRIPT, ...args]);

    currentProcess.stdout.on('data', (data) => {
        console.log(`[Python] ${data}`);
        io.emit('log', data.toString());
    });

    currentProcess.stderr.on('data', (data) => {
        console.log(`[Python] ${data}`);
        io.emit('log', data.toString());
    });

    currentProcess.on('close', (code) => {
        console.log(`Efecto terminado con código ${code}`);

        // Limpiar flag de pending kill
        pendingKill = false;

        // Solo resetear estado si el proceso terminó inesperadamente (código !== null)
        // Si code es null, significa que lo matamos con SIGTERM nosotros mismos
        if (code !== null && code !== 0) {
            console.log('⚠️ Proceso terminó inesperadamente, reseteando estado');
            currentProcess = null;
            currentEffect = null;
            lightsOn = false;
            emitStatus();
        } else {
            // Solo limpiar la referencia al proceso
            currentProcess = null;
        }
    });

    currentEffect = mode;
    lightsOn = true;

    emitStatus();
}

/**
 * Actualiza brillo del efecto activo
 */
function updateBrightness(newBrightness) {
    currentBrightness = Math.max(0.1, Math.min(1.0, newBrightness));

    // Si hay un efecto corriendo, reiniciarlo con el nuevo brillo
    if (currentEffect && currentProcess) {
        const effect = currentEffect;
        const params = {
            audioSource: selectedAudioSource,
            monitor: selectedMonitor,
            color: currentColor
        };
        startEffect(effect, params);
    }
}

/**
 * Actualiza color del efecto activo (solo para modos que lo soporten)
 */
function updateColor(r, g, b) {
    currentColor = { r, g, b };

    // Si es un efecto de color estático o pulse, actualizar
    if (currentEffect === 'static' || currentEffect === 'audio_pulse') {
        const params = {
            audioSource: selectedAudioSource,
            color: currentColor
        };
        startEffect(currentEffect, params);
    }
}

// ==================== API REST ====================

// Listar puertos USB disponibles
app.get('/api/ports', (req, res) => {
    const ports = runPythonCommand(['--list-ports']);
    if (ports) {
        res.json(ports);
    } else {
        res.status(500).json({ error: 'Error al listar puertos' });
    }
});

// Listar monitores disponibles
app.get('/api/monitors', (req, res) => {
    const monitors = runPythonCommand(['--list-monitors']);
    if (monitors) {
        res.json(monitors);
    } else {
        res.status(500).json({ error: 'Error al listar monitores' });
    }
});

// Listar fuentes de audio disponibles
app.get('/api/audio-sources', (req, res) => {
    const sources = runPythonCommand(['--list-audio']);
    if (sources) {
        res.json(sources);
    } else {
        res.status(500).json({ error: 'Error al listar fuentes de audio' });
    }
});

// Estado actual
app.get('/api/status', (req, res) => {
    res.json(getStatus());
});

// Configuración - Seleccionar puerto
app.post('/api/config/port', (req, res) => {
    const { port } = req.body;

    if (!port) {
        return res.status(400).json({ error: 'Puerto requerido' });
    }

    // Solo se aceptan puertos listados: así no se puede elegir uno excluido
    const ports = runPythonCommand(['--list-ports']);
    const match = ports && ports.find(p => p.device === port || p.tty === port);

    if (!match) {
        return res.status(400).json({ error: `Puerto no disponible: ${port}` });
    }

    selectedPort = match.device;
    selectedModel = null;
    emitStatus();
    console.log(`Puerto seleccionado: ${selectedPort}`);

    res.json({ success: true, port: selectedPort });
});

// Configuración - Seleccionar monitor
app.post('/api/config/monitor', (req, res) => {
    const { monitor } = req.body;

    if (monitor === undefined) {
        return res.status(400).json({ error: 'Monitor requerido' });
    }

    selectedMonitor = monitor;
    console.log(`Monitor seleccionado: ${selectedMonitor}`);

    res.json({ success: true, monitor: selectedMonitor });
});

// Configuración - Seleccionar fuente de audio
app.post('/api/config/audio-source', (req, res) => {
    const { source } = req.body;

    if (!source) {
        return res.status(400).json({ error: 'Fuente de audio requerida' });
    }

    selectedAudioSource = source;
    console.log(`Fuente de audio seleccionada: ${selectedAudioSource}`);

    res.json({ success: true, source: selectedAudioSource });
});

// Apagar luces
app.post('/api/lights/off', (req, res) => {
    console.log('Apagando luces y limpiando estado...');

    // Detener efecto actual y resetear estado
    stopCurrentEffect(true);

    if (selectedPort) {
        // Enviar comando de apagado
        const args = [
            '--port', selectedPort,
            '--brightness', '1',
            '--mode', 'off'
        ];

        const offProcess = spawn(PYTHON, [CONTROLLER_SCRIPT, ...args]);

        offProcess.on('close', () => {
            console.log('✓ Luces apagadas');
        });
    }

    // Resetear estado completo
    currentEffect = null;
    lightsOn = false;
    currentProcess = null;

    // Emitir estado actualizado
    emitStatus();

    res.json({ success: true });
});

// Color estático
app.post('/api/lights/color', requirePort, (req, res) => {
    const { r, g, b } = req.body;

    if (r === undefined || g === undefined || b === undefined) {
        return res.status(400).json({ error: 'Valores r, g, b requeridos' });
    }

    currentColor = {
        r: Math.max(0, Math.min(255, r)),
        g: Math.max(0, Math.min(255, g)),
        b: Math.max(0, Math.min(255, b))
    };

    console.log(`Cambiando color a RGB(${r}, ${g}, ${b}), efecto actual: ${currentEffect}`);

    // Si hay un efecto Pulse activo, actualizarlo
    if (currentEffect === 'audio_pulse') {
        console.log('Reiniciando efecto Pulse con nuevo color');
        startEffect('audio_pulse', {
            audioSource: selectedAudioSource,
            color: currentColor
        });
    }
    // Si ya hay un efecto estático activo, reiniciarlo con nuevo color
    else if (currentEffect === 'static') {
        console.log('Reiniciando modo estático con nuevo color');
        startEffect('static', { color: currentColor });
    }
    // Si no hay efecto o es otro efecto, cambiar a modo estático
    else {
        console.log('Cambiando a modo estático');
        startEffect('static', { color: currentColor });
    }

    res.json({ success: true, color: currentColor });
});

// Ajustar brillo (afecta al efecto activo)
app.post('/api/lights/brightness', (req, res) => {
    const { value } = req.body;

    if (value === undefined || value < 0 || value > 1) {
        return res.status(400).json({ error: 'Brillo debe estar entre 0 y 1' });
    }

    updateBrightness(value);

    res.json({ success: true, brightness: currentBrightness });
});

// Iniciar efecto de audio
app.post('/api/effects/audio/:effectId', requirePort, (req, res) => {
    const effectId = parseInt(req.params.effectId);

    if (effectId < 1 || effectId > 9) {
        return res.status(400).json({ error: 'ID de efecto debe estar entre 1 y 9' });
    }

    if (!selectedAudioSource) {
        return res.status(400).json({ error: 'Debes seleccionar una fuente de audio primero' });
    }

    const effectMap = {
        1: 'audio_vu',
        2: 'audio_visualizer',
        3: 'audio_party',
        4: 'audio_star',
        5: 'audio_sync',
        6: 'audio_sine',
        7: 'audio_bubbles',
        8: 'audio_circles',
        9: 'audio_pulse'
    };

    const effectMode = effectMap[effectId];
    const params = {
        audioSource: selectedAudioSource,
        color: currentColor  // Para pulse
    };

    startEffect(effectMode, params);

    res.json({ success: true, effect: effectMode });
});

// Modo ambient - Monitor específico
app.post('/api/effects/ambient', requirePort, (req, res) => {
    const { monitor, area } = req.body;

    const params = {
        monitor: monitor !== undefined ? monitor : selectedMonitor
    };

    if (area) {
        params.area = area;
    }

    startEffect('ambient', params);

    res.json({ success: true, effect: 'ambient', monitor: params.monitor, area: area });
});

// Modo ambient con selección de área
app.post('/api/effects/ambient/custom', requirePort, async (req, res) => {
    try {
        // Ejecutar script de selección de área
        const scriptPath = path.join(__dirname, '../../select_screen_area.py');
        const selectProcess = spawn(PYTHON, [scriptPath]);

        let stdout = '';
        let stderr = '';

        selectProcess.stdout.on('data', (data) => {
            stdout += data.toString();
        });

        selectProcess.stderr.on('data', (data) => {
            stderr += data.toString();
            io.emit('log', data.toString());
        });

        selectProcess.on('close', (code) => {
            if (code === 0) {
                try {
                    const area = JSON.parse(stdout.trim());

                    // Iniciar ambient con área personalizada
                    startEffect('ambient', { area });

                    res.json({
                        success: true,
                        effect: 'ambient_custom',
                        area: area
                    });
                } catch (e) {
                    res.status(500).json({ error: 'Error al parsear área seleccionada' });
                }
            } else {
                res.status(500).json({ error: stderr || 'Error al seleccionar área' });
            }
        });
    } catch (error) {
        res.status(500).json({ error: error.message });
    }
});

// Detener efecto actual
app.post('/api/effects/stop', (req, res) => {
    console.log('Deteniendo efecto y limpiando estado...');
    stopCurrentEffect(true);

    // Emitir estado actualizado
    emitStatus();

    res.json({ success: true });
});

// ==================== WEBSOCKET ====================

io.on('connection', (socket) => {
    console.log('Cliente conectado');

    // Enviar estado actual
    socket.emit('status', getStatus());

    socket.on('disconnect', () => {
        console.log('Cliente desconectado');
    });
});

// ==================== INICIAR SERVIDOR ====================

if (!fs.existsSync(PYTHON)) {
    console.error(`Falta el entorno de Python: ${PYTHON}`);
    console.error('Créalo con ./install.sh desde skydimo-web');
    process.exit(1);
}

server.on('error', (error) => {
    if (error.code !== 'EADDRINUSE') throw error;
    console.error(`El puerto ${PORT} ya está en uso. ¿Hay otro servidor de Skydimo abierto?`);
    process.exit(1);
});

server.listen(PORT, HOST, () => {
    console.log('='.repeat(70));
    console.log('SKYDIMO WEB CONTROL V2');
    console.log('='.repeat(70));
    console.log(`Servidor iniciado en http://localhost:${PORT}`);
    console.log(`API REST: http://localhost:${PORT}/api`);
    console.log('='.repeat(70));

    // Buscar las luces por su respuesta y vigilar si se desconectan
    watchPort();
    setInterval(watchPort, 1000);

    // Auto-seleccionar primera fuente de audio activa
    const sources = runPythonCommand(['--list-audio']);
    if (sources && sources.length > 0) {
        selectedAudioSource = sources[1].name;
        console.log(`Fuente de audio auto-seleccionada: ${selectedAudioSource}`);
    }
});

// Manejo de señales
process.on('SIGINT', () => {
    console.log('\nCerrando servidor...');
    stopCurrentEffect();
    process.exit(0);
});

process.on('SIGTERM', () => {
    console.log('\nCerrando servidor...');
    stopCurrentEffect();
    process.exit(0);
});
