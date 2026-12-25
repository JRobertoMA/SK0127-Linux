const express = require('express');
const http = require('http');
const socketIo = require('socket.io');
const fs = require('fs');
const path = require('path');
const { promisify } = require('util');
const { spawn, execFile } = require('child_process');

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
// Código con el que sale el controlador si pierde las luces
const EXIT_PORT_LOST = 3;
const CONTROLLER_SCRIPT = path.join(__dirname, '../skydimo_controller.py');
// Lo último que eligió el usuario, para retomarlo al volver a arrancar
const STATE_FILE = path.join(
    process.env.XDG_STATE_HOME || path.join(require('os').homedir(), '.local/state'),
    'sk0127-linux', 'estado.json');

// Estado global
let activeEffect = null;   // { mode, params } pedido por el usuario
let resumeEffect = null;   // Efecto que se retoma al reconectar las luces
let currentProcess = null; // { child, effect, closed, stopping } en marcha
let ambientOverlay = false; // Mostrar en pantalla de dónde sale cada color
let currentBrightness = 1.0;
let currentColor = { r: 255, g: 0, b: 0 };
let selectedPort = null; // null mientras las luces no estén conectadas
let selectedModel = null;
let selectedMonitor = 1;
let selectedAudioSource = '@DEFAULT_MONITOR@'; // Salida predeterminada del sistema
let closing = false; // El servidor se está cerrando: no se guarda el apagado

// En el orden de los botones de la web (1 a 9)
const AUDIO_MODES = ['audio_vu', 'audio_visualizer', 'audio_party', 'audio_star', 'audio_sync',
    'audio_sine', 'audio_bubbles', 'audio_circles', 'audio_pulse'];

// ==================== ESTADO GUARDADO ====================

function writeState() {
    const state = {
        effect: activeEffect || resumeEffect,
        brightness: currentBrightness,
        color: currentColor,
        monitor: selectedMonitor,
        audioSource: selectedAudioSource,
        overlay: ambientOverlay
    };
    try {
        fs.mkdirSync(path.dirname(STATE_FILE), { recursive: true });
        const tmp = `${STATE_FILE}.tmp`;
        fs.writeFileSync(tmp, JSON.stringify(state, null, 2));
        fs.renameSync(tmp, STATE_FILE);
    } catch (error) {
        console.error('No se pudo guardar el estado:', error.message);
    }
}

/**
 * Guarda lo que eligió el usuario. Al cerrar no se guarda: el servidor apaga
 * las luces, pero lo elegido es lo que había antes
 */
let saveTimer = null;
function saveState(delay = 0) {
    if (closing) return;
    clearTimeout(saveTimer);
    saveTimer = null;
    if (delay) {
        saveTimer = setTimeout(() => { saveTimer = null; writeState(); }, delay);
    } else {
        writeState();
    }
}

const isInt = v => Number.isInteger(v);
const isByte = v => isInt(v) && v >= 0 && v <= 255;

// Devuelve el efecto guardado si es válido, o null
function validEffect(effect) {
    if (!effect || typeof effect !== 'object' || !effect.params || typeof effect.params !== 'object') return null;
    const { mode, params } = effect;
    if (mode === 'static') return { mode, params: {} };
    if (AUDIO_MODES.includes(mode)) {
        return { mode, params: typeof params.audioSource === 'string' ? { audioSource: params.audioSource } : {} };
    }
    if (mode === 'ambient') {
        const a = params.area;
        if (a && [a.left, a.top, a.width, a.height].every(isInt) && a.width > 0 && a.height > 0) {
            return { mode, params: { area: { left: a.left, top: a.top, width: a.width, height: a.height } } };
        }
        return { mode, params: isInt(params.monitor) ? { monitor: params.monitor } : {} };
    }
    return null;
}

/**
 * Recupera lo guardado. El efecto queda pendiente y arranca en cuanto
 * aparecen las luces (findSkydimoPort). Lo que no sea válido se ignora
 */
function loadState() {
    let state;
    try {
        state = JSON.parse(fs.readFileSync(STATE_FILE, 'utf8'));
    } catch (error) {
        if (error.code !== 'ENOENT') {
            console.error(`Estado guardado ilegible (${STATE_FILE}), se empieza de cero:`, error.message);
        }
        return;
    }
    if (!state || typeof state !== 'object') return;

    if (typeof state.brightness === 'number' && state.brightness >= 0.1 && state.brightness <= 1) {
        currentBrightness = state.brightness;
    }
    const c = state.color;
    if (c && [c.r, c.g, c.b].every(isByte)) currentColor = { r: c.r, g: c.g, b: c.b };
    if (isInt(state.monitor)) selectedMonitor = state.monitor;
    if (typeof state.audioSource === 'string' && state.audioSource) selectedAudioSource = state.audioSource;
    if (typeof state.overlay === 'boolean') ambientOverlay = state.overlay;

    resumeEffect = validEffect(state.effect);
    console.log(resumeEffect ? `Se retomará: ${resumeEffect.mode}` : 'Estado recuperado: luces apagadas');
}

// Middleware
app.use(express.json());
app.use(express.static(path.join(__dirname, '../public')));

// ==================== FUNCIONES AUXILIARES ====================

/**
 * Ejecuta el controlador y devuelve el JSON que imprime, o null si falla
 */
async function runPythonCommand(args) {
    try {
        const { stdout } = await execFileAsync(PYTHON, [CONTROLLER_SCRIPT, ...args], { timeout: 10000 });
        return JSON.parse(stdout);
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
        effect: activeEffect ? activeEffect.mode : null,
        area: (activeEffect && activeEffect.params.area) || null,
        lightsOn: activeEffect !== null,
        resume: resumeEffect ? resumeEffect.mode : null, // se retomará al reconectar
        overlay: ambientOverlay,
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
        portSearch = runPythonCommand(['--find-port'])
            .then((found) => {
                if (found) {
                    selectedPort = found.device;
                    selectedModel = found.model;
                    console.log(`Luces ${found.model} encontradas en ${found.tty} (${found.device})`);
                    emitStatus();
                    if (resumeEffect) {
                        console.log(`Retomando efecto: ${resumeEffect.mode}`);
                        startEffect(resumeEffect.mode, resumeEffect.params);
                    }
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
function handleLightsLost() {
    console.log('Luces desconectadas');
    resumeEffect = activeEffect || resumeEffect;
    activeEffect = null;
    selectedPort = null;
    searchAttempts = 5; // por si fue un corte momentáneo
    enqueue(() => stopProcess('SIGTERM'));
    emitStatus();
}

let knownDevices = [];
let searchAttempts = 0;
function watchPort() {
    if (selectedPort && !fs.existsSync(selectedPort)) {
        handleLightsLost();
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
 * Cola de cambios: cada uno espera a que el proceso anterior suelte el puerto
 */
let queue = Promise.resolve();
function enqueue(task) {
    queue = queue.then(task).catch(error => console.error('Error cambiando de efecto:', error));
    return queue;
}

/**
 * Inicia un efecto. Si se piden varios seguidos, solo arranca el último
 */
function startEffect(mode, params = {}) {
    const effect = { mode, params };
    activeEffect = effect;
    resumeEffect = null;
    saveState();
    emitStatus();

    enqueue(async () => {
        if (activeEffect !== effect) return;
        // SIGUSR1: sale sin apagar las luces, para no parpadear entre efectos
        await stopProcess('SIGUSR1');
        if (activeEffect === effect && selectedPort) {
            spawnEffect(effect);
        }
    });
}

/**
 * Detiene el efecto y apaga las luces
 */
function turnOff() {
    activeEffect = null;
    resumeEffect = null;
    saveState();
    emitStatus();

    return enqueue(async () => {
        if (activeEffect) return; // se pidió otro efecto mientras tanto
        // Con código 0, el propio efecto ya apagó las luces al salir
        if (await stopProcess('SIGTERM') !== 0 && selectedPort) {
            await runPythonOff();
        }
    });
}

function runPythonOff() {
    return execFileAsync(PYTHON, [CONTROLLER_SCRIPT, '--port', selectedPort, '--mode', 'off'], { timeout: 10000 })
        .catch(error => console.error('Error apagando las luces:', error.message));
}

/**
 * Detiene el proceso en marcha y espera a que termine. Devuelve su código de
 * salida, o null si no había ninguno o lo cerró una señal
 */
async function stopProcess(signal) {
    const running = currentProcess;
    if (!running) return null;

    running.stopping = true;
    running.child.kill(signal);
    const timer = setTimeout(() => running.child.kill('SIGKILL'), 3000);
    const code = await running.closed;
    clearTimeout(timer);
    return code;
}

/**
 * Envía un cambio de brillo o color al efecto en marcha, sin reiniciarlo
 */
function sendCommand(command) {
    if (currentProcess && !currentProcess.stopping) {
        currentProcess.child.stdin.write(JSON.stringify(command) + '\n');
    }
}

/**
 * Lanza el proceso de un efecto
 */
function spawnEffect(effect) {
    const { mode, params } = effect;
    const args = [
        '--port', selectedPort,
        '--stdin-control',
        '--mode', mode,
        '--brightness', currentBrightness,
        '--color-r', currentColor.r,
        '--color-g', currentColor.g,
        '--color-b', currentColor.b
    ];

    if (params.audioSource) {
        args.push('--audio-source', params.audioSource);
    }

    if (params.monitor !== undefined) {
        args.push('--monitor', params.monitor);
    }

    if (mode === 'ambient' && ambientOverlay) {
        args.push('--overlay');
    }

    if (params.area) {
        args.push('--area-left', params.area.left);
        args.push('--area-top', params.area.top);
        args.push('--area-width', params.area.width);
        args.push('--area-height', params.area.height);
    }

    console.log('Iniciando efecto:', args.join(' '));

    const child = spawn(PYTHON, [CONTROLLER_SCRIPT, ...args.map(String)]);
    const running = { child, effect, stopping: false };
    currentProcess = running;

    for (const stream of [child.stdout, child.stderr]) {
        stream.on('data', (data) => {
            console.log(`[Python] ${data}`);
            io.emit('log', data.toString());
        });
    }
    // El proceso puede cerrarse justo al enviarle una orden
    child.stdin.on('error', () => {});
    child.on('error', error => console.error('Error ejecutando el efecto:', error.message));

    running.closed = new Promise((resolve) => {
        child.on('close', (code) => {
            console.log(`Efecto ${mode} terminado con código ${code}`);
            if (currentProcess === running) currentProcess = null;
            resolve(code);

            // Terminó por su cuenta y no hay otro pedido
            if (!running.stopping && activeEffect === effect) {
                if (code === EXIT_PORT_LOST || !fs.existsSync(selectedPort)) {
                    handleLightsLost();
                } else {
                    activeEffect = null;
                    emitStatus();
                }
            }
        });
    });
}

// ==================== API REST ====================

// Listar puertos USB disponibles
app.get('/api/ports', async (req, res) => {
    const ports = await runPythonCommand(['--list-ports']);
    if (ports) {
        res.json(ports);
    } else {
        res.status(500).json({ error: 'Error al listar puertos' });
    }
});

// Listar monitores disponibles
app.get('/api/monitors', async (req, res) => {
    const monitors = await runPythonCommand(['--list-monitors']);
    if (monitors) {
        res.json(monitors);
    } else {
        res.status(500).json({ error: 'Error al listar monitores' });
    }
});

// Listar fuentes de audio disponibles
app.get('/api/audio-sources', async (req, res) => {
    const sources = await runPythonCommand(['--list-audio']);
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
app.post('/api/config/port', async (req, res) => {
    const { port } = req.body;

    if (!port) {
        return res.status(400).json({ error: 'Puerto requerido' });
    }

    // Solo se aceptan puertos listados: así no se puede elegir uno excluido
    const ports = await runPythonCommand(['--list-ports']);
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
    saveState();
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
    saveState();
    console.log(`Fuente de audio seleccionada: ${selectedAudioSource}`);

    res.json({ success: true, source: selectedAudioSource });
});

// Apagar luces
app.post('/api/lights/off', (req, res) => {
    turnOff();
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

    // Color fijo y Pulse lo cambian en marcha; con cualquier otro, pasa a color fijo
    if (activeEffect && ['static', 'audio_pulse'].includes(activeEffect.mode)) {
        sendCommand({ color: [currentColor.r, currentColor.g, currentColor.b] });
        saveState();
        emitStatus();
    } else {
        startEffect('static');
    }

    res.json({ success: true, color: currentColor });
});

// Ajustar brillo (afecta al efecto activo)
app.post('/api/lights/brightness', (req, res) => {
    const { value } = req.body;

    if (value === undefined || value < 0 || value > 1) {
        return res.status(400).json({ error: 'Brillo debe estar entre 0 y 1' });
    }

    currentBrightness = Math.max(0.1, value);
    sendCommand({ brightness: currentBrightness });
    saveState(1000); // el control se arrastra: se guarda al soltarlo
    emitStatus();

    res.json({ success: true, brightness: currentBrightness });
});

// Iniciar efecto de audio
app.post('/api/effects/audio/:effectId', requirePort, (req, res) => {
    const effectId = parseInt(req.params.effectId);

    if (!(effectId >= 1 && effectId <= AUDIO_MODES.length)) {
        return res.status(400).json({ error: 'ID de efecto debe estar entre 1 y 9' });
    }

    const effectMode = AUDIO_MODES[effectId - 1];
    startEffect(effectMode, { audioSource: selectedAudioSource });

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

// Mostrar u ocultar la superposición de ambient (se recuerda para el próximo)
app.post('/api/effects/ambient/overlay', (req, res) => {
    const { enabled } = req.body;

    if (typeof enabled !== 'boolean') {
        return res.status(400).json({ error: 'enabled debe ser true o false' });
    }

    ambientOverlay = enabled;
    saveState();
    if (activeEffect && activeEffect.mode === 'ambient') {
        sendCommand({ overlay: enabled });
    }
    emitStatus();

    res.json({ success: true, overlay: enabled });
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
    turnOff();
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
    console.error('Créalo con ./install.sh en la carpeta del proyecto');
    process.exit(1);
}

loadState();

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
});

// Al cerrar, apagar las luces si había un efecto en marcha
async function shutdown() {
    if (closing) return;
    // Un brillo pendiente de guardar se guarda ya; el apagado de después, no
    if (saveTimer) saveState();
    closing = true;
    console.log('\nCerrando servidor...');
    if (currentProcess) await turnOff();
    process.exit(0);
}

process.on('SIGINT', shutdown);
process.on('SIGTERM', shutdown);
