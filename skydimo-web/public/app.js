// Conexión WebSocket
const socket = io();

// Referencias a elementos DOM
const statusDot = document.getElementById('statusDot');
const statusText = document.getElementById('statusText');
const btnPower = document.getElementById('btnPower');
const powerText = document.getElementById('powerText');
const btnOff = document.getElementById('btnOff');
const btnAmbient = document.getElementById('btnAmbient');
const btnAmbientCustom = document.getElementById('btnAmbientCustom');
const ambientInfo = document.getElementById('ambientInfo');
const ambientAreaText = document.getElementById('ambientAreaText');
const btnOverlay = document.getElementById('btnOverlay');
const overlayText = document.getElementById('overlayText');
const btnSetColor = document.getElementById('btnSetColor');
const colorPicker = document.getElementById('colorPicker');
const brightnessSlider = document.getElementById('brightnessSlider');
const brightnessValue = document.getElementById('brightnessValue');
const logContainer = document.getElementById('logContainer');
const effectButtons = document.querySelectorAll('.effect-btn');
const presetColorButtons = document.querySelectorAll('.color-btn');

// Selectores de configuración
const portSelect = document.getElementById('portSelect');
const monitorSelect = document.getElementById('monitorSelect');
const audioSelect = document.getElementById('audioSelect');

// Estado de la aplicación
let currentState = {
    lightsOn: false,
    effect: null,
    brightness: 1.0,
    color: { r: 255, g: 0, b: 0 },
    connected: null, // null hasta recibir el primer estado del servidor
    port: null,
    monitor: 1,
    audioSource: null
};

let brightnessTimeout;
let draggingBrightness = false;

// ==================== WEBSOCKET EVENTS ====================

socket.on('connect', () => {
    addLog('Conectado al servidor', 'success');
});

socket.on('disconnect', () => {
    addLog('Desconectado del servidor', 'error');
    updateConnection();
});

socket.on('status', (status) => {
    const previous = currentState;
    currentState = { ...currentState, ...status };
    updateUI();

    if (status.connected !== previous.connected) {
        if (status.connected) {
            addLog(`✓ Luces ${status.model || ''} conectadas`, 'success');
        } else {
            addLog('Luces desconectadas. Conéctalas al hub y se detectarán solas', 'error');
        }
        // En la primera carga ya lo hace init()
        if (previous.connected !== null) loadPorts();
    }
});

socket.on('log', (message) => {
    addLog(message);
});

socket.on('error', (message) => {
    addLog(message, 'error');
});

// ==================== API CALLS ====================

async function apiCall(endpoint, method = 'GET', data = null) {
    try {
        const options = {
            method,
            headers: {
                'Content-Type': 'application/json'
            }
        };

        if (data && method !== 'GET') {
            options.body = JSON.stringify(data);
        }

        const response = await fetch(`/api${endpoint}`, options);
        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.error || 'Error en la petición');
        }

        return result;
    } catch (error) {
        console.error('Error en API:', error);
        addLog(`Error: ${error.message}`, 'error');
        throw error;
    }
}

// ==================== CONTROL FUNCTIONS ====================

async function turnOffLights() {
    addLog('Apagando luces...');
    await apiCall('/lights/off', 'POST');
}

async function setColor(r, g, b) {
    addLog(`Estableciendo color RGB(${r}, ${g}, ${b})...`);
    await apiCall('/lights/color', 'POST', { r, g, b });
}

async function setBrightness(value) {
    const brightness = value / 100;
    await apiCall('/lights/brightness', 'POST', { value: brightness });
}

async function startAudioEffect(effectId) {
    addLog(`Iniciando efecto de audio ${effectId}...`);
    await apiCall(`/effects/audio/${effectId}`, 'POST');
}

async function startAmbientMode() {
    const monitor = parseInt(monitorSelect.value);
    const monitorName = monitorSelect.options[monitorSelect.selectedIndex].text;

    addLog(`Iniciando modo ambient: ${monitorName}...`);
    await apiCall('/effects/ambient', 'POST', { monitor });
}

async function startAmbientCustom() {
    addLog('Iniciando modo ambient: Área Personalizada...');
    addLog('⏳ Tienes 3 segundos para cambiar a la ventana que deseas capturar', 'info');
    addLog('⚠️ Luego selecciona el área arrastrando el mouse', 'info');

    const result = await apiCall('/effects/ambient/custom', 'POST');

    if (result.area) {
        addLog(`✓ Área configurada: ${result.area.width}x${result.area.height}`, 'success');
    }

    return result;
}

async function stopEffect() {
    addLog('Deteniendo efecto...');
    await apiCall('/effects/stop', 'POST');
}

// ==================== UI FUNCTIONS ====================

// Distingue si falta el servidor o si faltan las luces
function updateConnection() {
    const lights = socket.connected && currentState.connected;
    statusDot.classList.toggle('connected', Boolean(lights));
    statusDot.classList.toggle('no-lights', socket.connected && !lights);

    if (!socket.connected) {
        statusText.textContent = 'Sin conexión con el servidor';
    } else {
        statusText.textContent = lights ? 'Luces conectadas' : 'Luces desconectadas';
    }
}

function setActive(button, active) {
    button.classList.toggle('active', active);
    button.setAttribute('aria-pressed', active);
}

function updateUI() {
    updateConnection();

    // Actualizar texto del botón de encendido
    if (currentState.lightsOn) {
        powerText.textContent = 'Encendido';
        btnPower.style.opacity = '1';
    } else {
        powerText.textContent = 'Apagado';
        btnPower.style.opacity = '0.6';
    }

    // Marcar el efecto activo
    effectButtons.forEach(btn => setActive(btn, currentState.effect === btn.dataset.mode));

    const isAmbient = currentState.effect === 'ambient';
    const area = currentState.area;
    setActive(btnAmbient, isAmbient && !area);
    setActive(btnAmbientCustom, isAmbient && Boolean(area));

    btnOverlay.setAttribute('aria-pressed', Boolean(currentState.overlay));
    overlayText.textContent = currentState.overlay ? 'Ocultar superposición' : 'Mostrar superposición';

    ambientInfo.style.display = area ? 'block' : 'none';
    if (area) {
        ambientAreaText.textContent = `${area.width}x${area.height} en (${area.left}, ${area.top})`;
    }

    // El servidor puede cambiar de puerto si las luces se reconectan
    if (currentState.port) {
        portSelect.value = currentState.port;
    }

    // Actualizar brillo
    // (no mientras se arrastra el control: volvería atrás)
    if (currentState.brightness !== undefined && !draggingBrightness) {
        const brightnessPercent = Math.round(currentState.brightness * 100);
        brightnessSlider.value = brightnessPercent;
        brightnessValue.textContent = `${brightnessPercent}%`;
    }
}

function addLog(message, type = 'info') {
    const logMessage = document.createElement('div');
    logMessage.className = `log-message ${type}`;

    const timestamp = new Date().toLocaleTimeString();
    logMessage.textContent = `[${timestamp}] ${message}`;

    logContainer.appendChild(logMessage);
    logContainer.scrollTop = logContainer.scrollHeight;

    // Limitar a 50 mensajes
    while (logContainer.children.length > 50) {
        logContainer.removeChild(logContainer.firstChild);
    }
}

function hexToRgb(hex) {
    const result = /^#?([a-f\d]{2})([a-f\d]{2})([a-f\d]{2})$/i.exec(hex);
    return result ? {
        r: parseInt(result[1], 16),
        g: parseInt(result[2], 16),
        b: parseInt(result[3], 16)
    } : null;
}

// ==================== EVENT LISTENERS ====================

// Botón de apagado
btnOff.addEventListener('click', () => {
    turnOffLights();
});

// Selector de color
btnSetColor.addEventListener('click', () => {
    const color = hexToRgb(colorPicker.value);
    if (color) {
        setColor(color.r, color.g, color.b);
    }
});

// Colores preset
presetColorButtons.forEach(btn => {
    btn.addEventListener('click', () => {
        const hex = btn.dataset.color;
        colorPicker.value = hex;
        const color = hexToRgb(hex);
        if (color) {
            setColor(color.r, color.g, color.b);
        }
    });
});

// Control de brillo
brightnessSlider.addEventListener('input', (e) => {
    const value = e.target.value;
    draggingBrightness = true;
    brightnessValue.textContent = `${value}%`;

    // Debounce para no hacer demasiadas llamadas
    clearTimeout(brightnessTimeout);
    brightnessTimeout = setTimeout(() => {
        setBrightness(value);
    }, 80);
});
brightnessSlider.addEventListener('change', () => { draggingBrightness = false; });

// Botones de efectos de audio
effectButtons.forEach(btn => {
    btn.addEventListener('click', () => {
        const effectId = parseInt(btn.dataset.effect);
        startAudioEffect(effectId);
    });
});

// Botones de modo ambient
btnOverlay.addEventListener('click', () => {
    apiCall('/effects/ambient/overlay', 'POST', { enabled: !currentState.overlay });
});

btnAmbient.addEventListener('click', () => {
    startAmbientMode();
});

btnAmbientCustom.addEventListener('click', async () => {
    // Deshabilitar botón mientras se selecciona
    btnAmbientCustom.disabled = true;
    btnAmbientCustom.textContent = 'Seleccionando área...';

    try {
        await startAmbientCustom();
    } catch (error) {
        addLog(`Error al seleccionar área: ${error.message}`, 'error');
    } finally {
        btnAmbientCustom.disabled = false;
        btnAmbientCustom.innerHTML = '<span class="icon">✂️</span><span>Área Personalizada</span>';
    }
});

// Botón de encendido/apagado
btnPower.addEventListener('click', () => {
    if (currentState.lightsOn) {
        turnOffLights();
    } else {
        // Encender con el último color conocido
        setColor(currentState.color.r, currentState.color.g, currentState.color.b);
    }
});

// Event listeners para selectores de configuración
portSelect.addEventListener('change', async (e) => {
    const port = e.target.value;
    try {
        await apiCall('/config/port', 'POST', { port });
        addLog(`✓ Puerto USB cambiado a: ${port}`, 'success');
    } catch (error) {
        addLog(`Error al cambiar puerto: ${error.message}`, 'error');
    }
});

monitorSelect.addEventListener('change', async (e) => {
    const monitor = parseInt(e.target.value);
    try {
        await apiCall('/config/monitor', 'POST', { monitor });
        addLog(`✓ Monitor cambiado a: ${monitorSelect.options[monitorSelect.selectedIndex].text}`, 'success');
    } catch (error) {
        addLog(`Error al cambiar monitor: ${error.message}`, 'error');
    }
});

audioSelect.addEventListener('change', async (e) => {
    const source = e.target.value;
    try {
        await apiCall('/config/audio-source', 'POST', { source });
        addLog(`✓ Fuente de audio cambiada`, 'success');
    } catch (error) {
        addLog(`Error al cambiar fuente de audio: ${error.message}`, 'error');
    }
});

// ==================== FUNCIONES DE CARGA ====================

async function loadPorts() {
    try {
        const ports = await apiCall('/ports');
        portSelect.innerHTML = '';

        if (!ports || ports.length === 0) {
            portSelect.innerHTML = '<option value="">No se encontraron puertos</option>';
            return;
        }

        ports.forEach(port => {
            const option = document.createElement('option');
            option.value = port.device;
            option.textContent = `${port.description} (${port.tty})`;
            option.title = port.device;
            portSelect.appendChild(option);
        });

        // Si hay un puerto seleccionado en el estado, seleccionarlo
        if (currentState.port) {
            portSelect.value = currentState.port;
        }

        addLog(`✓ Cargados ${ports.length} puerto(s) USB`, 'success');
    } catch (error) {
        portSelect.innerHTML = '<option value="">Error al cargar puertos</option>';
        addLog('Error al cargar puertos USB', 'error');
    }
}

async function loadMonitors() {
    try {
        const monitors = await apiCall('/monitors');
        monitorSelect.innerHTML = '';

        if (!monitors || monitors.length === 0) {
            monitorSelect.innerHTML = '<option value="">No se encontraron monitores</option>';
            return;
        }

        monitors.forEach(monitor => {
            const option = document.createElement('option');
            option.value = monitor.id;
            option.textContent = `${monitor.name} (${monitor.width}x${monitor.height})`;
            monitorSelect.appendChild(option);
        });

        // Seleccionar el monitor del estado
        if (currentState.monitor !== undefined) {
            monitorSelect.value = currentState.monitor;
        }

        addLog(`✓ Cargados ${monitors.length} monitor(es)`, 'success');
    } catch (error) {
        monitorSelect.innerHTML = '<option value="">Error al cargar monitores</option>';
        addLog('Error al cargar monitores', 'error');
    }
}

async function loadAudioSources() {
    try {
        const sources = await apiCall('/audio-sources');
        audioSelect.innerHTML = '';

        if (!sources || sources.length === 0) {
            audioSelect.innerHTML = '<option value="">No se encontraron fuentes de audio</option>';
            return;
        }

        sources.forEach(source => {
            const option = document.createElement('option');
            option.value = source.name;
            option.textContent = source.description || source.name;
            audioSelect.appendChild(option);
        });

        // Si hay una fuente seleccionada en el estado, seleccionarla
        if (currentState.audioSource) {
            audioSelect.value = currentState.audioSource;
        }

        addLog(`✓ Cargadas ${sources.length} fuente(s) de audio`, 'success');
    } catch (error) {
        audioSelect.innerHTML = '<option value="">Error al cargar fuentes</option>';
        addLog('Error al cargar fuentes de audio', 'error');
    }
}

// ==================== INICIALIZACIÓN ====================

// Cargar estado inicial
async function init() {
    try {
        // Cargar configuración disponible
        await Promise.all([
            loadPorts(),
            loadMonitors(),
            loadAudioSources()
        ]);

        // Cargar estado actual
        const status = await apiCall('/status');
        currentState = { ...currentState, ...status };
        updateUI();

        // Actualizar selectores con valores del estado
        if (currentState.port) portSelect.value = currentState.port;
        if (currentState.monitor !== undefined) monitorSelect.value = currentState.monitor;
        if (currentState.audioSource) audioSelect.value = currentState.audioSource;

        addLog('✓ Sistema inicializado correctamente', 'success');
    } catch (error) {
        addLog('Error al cargar el estado inicial', 'error');
    }
}

// Iniciar cuando el DOM esté listo
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
} else {
    init();
}
