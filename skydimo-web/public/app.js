// Conexión WebSocket
const socket = io();

const $ = (id) => document.getElementById(id);

// Barra de estado
const statusDot = $('statusDot');
const statusText = $('statusText');
const nowText = $('nowText');
const nowChip = $('nowChip');
const statusBar = document.querySelector('.status-bar');
const powerSwitch = $('powerSwitch');
const powerText = $('powerText');
const brightnessSlider = $('brightnessSlider');
const brightnessValue = $('brightnessValue');
const alertText = $('alertText');

// Vistas
const navItems = document.querySelectorAll('.nav-item');
const views = document.querySelectorAll('.view');

// Música, Ambient y color
const effectButtons = document.querySelectorAll('.effect-btn');
const btnAmbient = $('btnAmbient');
const btnAmbientCustom = $('btnAmbientCustom');
const ambientMonitorText = $('ambientMonitorText');
const ambientCustomName = $('ambientCustomName');
const ambientCustomText = $('ambientCustomText');
const ambientInfo = $('ambientInfo');
const ambientAreaText = $('ambientAreaText');
const overlaySwitch = $('overlaySwitch');
const presetColorButtons = document.querySelectorAll('.color-btn');
const colorPicker = $('colorPicker');
const colorHex = $('colorHex');
const btnSetColor = $('btnSetColor');

// Configuración y registro
const portSelect = $('portSelect');
const monitorSelect = $('monitorSelect');
const audioSelect = $('audioSelect');
const modelText = $('modelText');
const portPathText = $('portPathText');
const logContainer = $('logContainer');

// Botones que encienden algo: necesitan las luces conectadas
const startButtons = [...effectButtons, btnAmbient, btnAmbientCustom, ...presetColorButtons, btnSetColor, powerSwitch];

const CUSTOM_AREA_TEXT = 'Elige con el ratón la zona que se captura.';
const VIEW_KEY = 'skydimo-vista';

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
let selectingArea = false;
let alertTimeout;

// ==================== WEBSOCKET EVENTS ====================

socket.on('connect', () => {
    addLog('Conectado al servidor', 'success');
    updateConnection();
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
            addLog(`Luces ${status.model || ''} conectadas`, 'success');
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
        showAlert(error.message);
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
    await apiCall('/lights/brightness', 'POST', { value: value / 100 });
}

async function startAudioEffect(effectId) {
    addLog(`Iniciando efecto de audio ${effectId}...`);
    await apiCall(`/effects/audio/${effectId}`, 'POST');
}

async function startAmbientMode() {
    const monitor = parseInt(monitorSelect.value) || currentState.monitor;
    addLog(`Iniciando Ambient: ${monitorName(monitor)}...`);
    await apiCall('/effects/ambient', 'POST', { monitor });
}

async function startAmbientCustom() {
    addLog('Iniciando Ambient con área personalizada...');
    addLog('Tienes 3 segundos para cambiar a la ventana que quieras capturar; luego arrastra el ratón sobre el área');

    const result = await apiCall('/effects/ambient/custom', 'POST');

    if (result.area) {
        addLog(`Área configurada: ${result.area.width}x${result.area.height}`, 'success');
    }

    return result;
}

// ==================== UI FUNCTIONS ====================

function monitorName(id) {
    const option = [...monitorSelect.options].find(o => o.value === String(id));
    return option ? option.textContent : `Monitor ${id}`;
}

function effectName(mode) {
    const button = [...effectButtons].find(b => b.dataset.mode === mode);
    return button ? button.querySelector('.tile-name').textContent : mode;
}

function toHex({ r, g, b }) {
    return '#' + [r, g, b].map(c => c.toString(16).padStart(2, '0')).join('');
}

// Qué están haciendo las luces, en palabras
function describeNow() {
    const { effect, area, color, resume } = currentState;
    if (!effect && resume) return `${resume === 'static' ? 'Color fijo' : resume === 'ambient' ? 'Ambient' : effectName(resume)}, al reconectar`;
    if (!effect) return 'Apagadas';
    if (effect === 'static') return `Color fijo ${toHex(color).toUpperCase()}`;
    if (effect === 'ambient') {
        return area ? `Ambient, área ${area.width}x${area.height}` : `Ambient, ${monitorName(currentState.monitor)}`;
    }
    return effectName(effect);
}

// Distingue si falta el servidor o si faltan las luces
function updateConnection() {
    const lights = socket.connected && currentState.connected;
    statusDot.classList.toggle('connected', Boolean(lights));
    statusDot.classList.toggle('no-lights', socket.connected && !lights);
    statusBar.classList.toggle('is-lost', !socket.connected);
    statusBar.classList.toggle('is-offline', socket.connected && currentState.connected === false);

    if (!socket.connected) {
        statusText.textContent = 'Sin conexión con el servidor';
    } else if (currentState.connected === null) {
        statusText.textContent = 'Buscando las luces…';
    } else if (lights) {
        statusText.textContent = `Luces conectadas${currentState.model ? ` · ${currentState.model}` : ''}`;
    } else {
        statusText.textContent = 'Luces desconectadas: conéctalas al hub';
    }

    const usable = Boolean(lights);
    startButtons.forEach(button => {
        button.disabled = !usable || (button === btnAmbientCustom && selectingArea);
    });
    // Apagar siempre es posible, también un efecto que espera a que vuelvan las luces
    if (isOn() && socket.connected) powerSwitch.disabled = false;
}

// Encendidas, o a punto de volver a encenderse al reconectar
function isOn() {
    return Boolean(currentState.lightsOn || currentState.resume);
}

function setActive(button, active) {
    button.classList.toggle('active', active);
    button.setAttribute('aria-pressed', active);
}

function updateUI() {
    updateConnection();

    nowText.textContent = describeNow();
    // El color que muestran las luces, cuando es uno solo
    const solid = currentState.effect === 'static' || currentState.effect === 'audio_pulse';
    nowChip.hidden = !solid;
    if (solid) nowChip.style.setProperty('--chip', toHex(currentState.color));

    powerSwitch.setAttribute('aria-checked', isOn());
    powerText.textContent = currentState.lightsOn ? 'Encendidas' : currentState.resume ? 'En espera' : 'Apagadas';

    // Marcar el modo activo
    effectButtons.forEach(btn => setActive(btn, currentState.effect === btn.dataset.mode));

    const isAmbient = currentState.effect === 'ambient';
    const area = currentState.area;
    setActive(btnAmbient, isAmbient && !area);
    setActive(btnAmbientCustom, isAmbient && Boolean(area));
    ambientMonitorText.textContent = monitorName(currentState.monitor);

    overlaySwitch.setAttribute('aria-checked', Boolean(currentState.overlay));

    ambientInfo.hidden = !area;
    if (area) {
        ambientAreaText.textContent = `${area.width}x${area.height} en (${area.left}, ${area.top})`;
    }

    const currentHex = toHex(currentState.color);
    presetColorButtons.forEach(btn => {
        btn.classList.toggle('active', currentState.effect === 'static' && btn.dataset.color === currentHex);
    });

    modelText.textContent = currentState.model || '-';
    portPathText.textContent = currentState.port || '-';

    // El servidor puede cambiar de puerto si las luces se reconectan
    if (currentState.port) {
        portSelect.value = currentState.port;
    }
    if (currentState.monitor !== undefined) monitorSelect.value = currentState.monitor;

    // No mientras se arrastra el control: volvería atrás
    if (currentState.brightness !== undefined && !draggingBrightness) {
        const brightnessPercent = Math.round(currentState.brightness * 100);
        brightnessSlider.value = brightnessPercent;
        brightnessValue.textContent = `${brightnessPercent} %`;
    }
}

function showAlert(message) {
    alertText.textContent = message;
    alertText.hidden = false;
    clearTimeout(alertTimeout);
    alertTimeout = setTimeout(() => { alertText.hidden = true; }, 6000);
}

function addLog(message, type = 'info') {
    // Los mensajes del controlador pueden traer marcas o varias líneas
    const text = String(message).replace(/^[\u2713\u2714\u23f3\u26a0\ufe0f\u274c\s]+/u, '').trim();
    if (!text) return;

    const item = document.createElement('li');
    item.className = type;
    const time = document.createElement('time');
    time.textContent = new Date().toLocaleTimeString('es', { hour12: false });
    const body = document.createElement('span');
    body.textContent = text;
    item.append(time, body);

    const atBottom = logContainer.scrollTop + logContainer.clientHeight >= logContainer.scrollHeight - 8;
    logContainer.appendChild(item);
    if (atBottom) logContainer.scrollTop = logContainer.scrollHeight;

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

// ==================== VISTAS ====================

function showView(name, focus = false) {
    navItems.forEach(item => {
        const selected = item.dataset.view === name;
        item.setAttribute('aria-selected', selected);
        item.tabIndex = selected ? 0 : -1;
        if (selected && focus) item.focus();
    });
    views.forEach(view => { view.hidden = view.id !== `view-${name}`; });
    localStorage.setItem(VIEW_KEY, name);
}

// La vista del modo activo
function defaultView() {
    const effect = currentState.effect;
    if (effect === 'ambient') return 'ambient';
    if (effect === 'static') return 'color';
    return 'music';
}

navItems.forEach((item, index) => {
    item.addEventListener('click', () => showView(item.dataset.view));
    item.addEventListener('keydown', (e) => {
        const step = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[e.key];
        if (!step) return;
        e.preventDefault();
        const next = navItems[(index + step + navItems.length) % navItems.length];
        showView(next.dataset.view, true);
    });
});

// ==================== EVENT LISTENERS ====================

powerSwitch.addEventListener('click', () => {
    if (isOn()) {
        turnOffLights();
    } else {
        // Encender con el último color conocido
        setColor(currentState.color.r, currentState.color.g, currentState.color.b);
    }
});

brightnessSlider.addEventListener('input', (e) => {
    const value = e.target.value;
    draggingBrightness = true;
    brightnessValue.textContent = `${value} %`;

    // Debounce para no hacer demasiadas llamadas
    clearTimeout(brightnessTimeout);
    brightnessTimeout = setTimeout(() => {
        setBrightness(value);
    }, 80);
});
brightnessSlider.addEventListener('change', () => { draggingBrightness = false; });

effectButtons.forEach(btn => {
    btn.addEventListener('click', () => {
        startAudioEffect(parseInt(btn.dataset.effect));
    });
});

btnAmbient.addEventListener('click', () => {
    startAmbientMode();
});

btnAmbientCustom.addEventListener('click', async () => {
    selectingArea = true;
    btnAmbientCustom.setAttribute('aria-busy', 'true');
    ambientCustomName.textContent = 'Seleccionando área…';
    ambientCustomText.textContent = 'Cambia a la ventana que quieras capturar y arrastra el ratón sobre ella.';
    updateConnection();

    try {
        await startAmbientCustom();
    } catch (error) {
        addLog(`Error al seleccionar área: ${error.message}`, 'error');
    } finally {
        selectingArea = false;
        btnAmbientCustom.removeAttribute('aria-busy');
        ambientCustomName.textContent = 'Área personalizada';
        ambientCustomText.textContent = CUSTOM_AREA_TEXT;
        updateConnection();
    }
});

overlaySwitch.addEventListener('click', () => {
    apiCall('/effects/ambient/overlay', 'POST', { enabled: !currentState.overlay });
});

presetColorButtons.forEach(btn => {
    btn.addEventListener('click', () => {
        const hex = btn.dataset.color;
        colorPicker.value = hex;
        colorHex.textContent = hex.toUpperCase();
        const color = hexToRgb(hex);
        if (color) setColor(color.r, color.g, color.b);
    });
});

colorPicker.addEventListener('input', () => {
    colorHex.textContent = colorPicker.value.toUpperCase();
});

btnSetColor.addEventListener('click', () => {
    const color = hexToRgb(colorPicker.value);
    if (color) setColor(color.r, color.g, color.b);
});

portSelect.addEventListener('change', async (e) => {
    const port = e.target.value;
    try {
        await apiCall('/config/port', 'POST', { port });
        addLog(`Puerto USB cambiado a: ${port}`, 'success');
    } catch (error) {
        addLog(`Error al cambiar puerto: ${error.message}`, 'error');
    }
});

monitorSelect.addEventListener('change', async (e) => {
    const monitor = parseInt(e.target.value);
    try {
        await apiCall('/config/monitor', 'POST', { monitor });
        currentState.monitor = monitor;
        updateUI();
        addLog(`Monitor cambiado a: ${monitorName(monitor)}`, 'success');
    } catch (error) {
        addLog(`Error al cambiar monitor: ${error.message}`, 'error');
    }
});

audioSelect.addEventListener('change', async (e) => {
    const source = e.target.value;
    try {
        await apiCall('/config/audio-source', 'POST', { source });
        addLog('Fuente de audio cambiada', 'success');
    } catch (error) {
        addLog(`Error al cambiar fuente de audio: ${error.message}`, 'error');
    }
});

// ==================== FUNCIONES DE CARGA ====================

function fillSelect(select, items, emptyText) {
    select.innerHTML = '';
    if (!items || items.length === 0) {
        select.innerHTML = `<option value="">${emptyText}</option>`;
        return false;
    }
    items.forEach(({ value, text, title }) => {
        const option = document.createElement('option');
        option.value = value;
        option.textContent = text;
        if (title) option.title = title;
        select.appendChild(option);
    });
    return true;
}

async function loadPorts() {
    try {
        const ports = await apiCall('/ports');
        const filled = fillSelect(portSelect, ports.map(port => ({
            value: port.device,
            text: `${port.description} (${port.tty})`,
            title: port.device
        })), 'No se encontraron puertos');

        if (filled && currentState.port) portSelect.value = currentState.port;
        if (filled) addLog(`Cargados ${ports.length} puerto(s) USB`, 'success');
    } catch (error) {
        portSelect.innerHTML = '<option value="">Error al cargar puertos</option>';
    }
}

async function loadMonitors() {
    try {
        const monitors = await apiCall('/monitors');
        const filled = fillSelect(monitorSelect, monitors.map(monitor => ({
            value: monitor.id,
            text: `${monitor.name} (${monitor.width}x${monitor.height})`
        })), 'No se encontraron monitores');

        if (filled && currentState.monitor !== undefined) monitorSelect.value = currentState.monitor;
        if (filled) addLog(`Cargados ${monitors.length} monitor(es)`, 'success');
    } catch (error) {
        monitorSelect.innerHTML = '<option value="">Error al cargar monitores</option>';
    }
}

async function loadAudioSources() {
    try {
        const sources = await apiCall('/audio-sources');
        const filled = fillSelect(audioSelect, sources.map(source => ({
            value: source.name,
            text: source.description || source.name,
            title: source.name
        })), 'No se encontraron fuentes de audio');

        if (filled && currentState.audioSource) audioSelect.value = currentState.audioSource;
        if (filled) addLog(`Cargadas ${sources.length} fuente(s) de audio`, 'success');
    } catch (error) {
        audioSelect.innerHTML = '<option value="">Error al cargar fuentes</option>';
    }
}

// ==================== INICIALIZACIÓN ====================

async function init() {
    updateConnection();
    showView(localStorage.getItem(VIEW_KEY) || 'music');

    try {
        await Promise.all([loadPorts(), loadMonitors(), loadAudioSources()]);

        const status = await apiCall('/status');
        currentState = { ...currentState, ...status };
        // Con algo encendido, abrir su vista; si no, la última que se usó
        if (currentState.effect) showView(defaultView());
        updateUI();

        if (currentState.audioSource) audioSelect.value = currentState.audioSource;

        addLog('Sistema inicializado correctamente', 'success');
    } catch (error) {
        addLog('Error al cargar el estado inicial', 'error');
    }
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
} else {
    init();
}
