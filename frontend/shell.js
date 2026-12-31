// ── ESTRUCTURA: menú, historial e inicio ─────────────────────────────────────
const CON_HISTORIAL = ['chat', 'agente', 'hipotesis', 'redactar', 'documentos'];

const HERRAMIENTAS = [
  ['chat', 'Chat', 'Pregunta y analiza documentos', 'vino'],
  ['documentos', 'Documentos', 'Pregunta sobre varios a la vez', 'azul'],
  ['deepsearch', 'Deep Search', 'Fuentes actualizadas de la web', 'gris'],
  ['agente', 'Agente', 'Estado del arte y vacíos', 'azul'],
  ['arxiv', 'ArXiv', 'Busca artículos y cítalos', 'gris'],
  ['hipotesis', 'Hipótesis', 'Variables e indicadores', 'vino'],
  ['redactar', 'Redactar', 'Texto académico APA / IEEE', 'oro'],
  ['citas', 'Citas', 'Guarda y verifica referencias', 'azul'],
  ['detector', 'Detector IA', 'Estima y revisa tu texto', 'vino']
];

const iconoDe = id => document.querySelector(`#nav-${id} svg`)?.outerHTML || '';
const esCelular = () => window.matchMedia('(max-width: 900px)').matches;
const sinMovimiento = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;
let datosListos = false;

// Cambio de pestaña pedido por el usuario: fundido y, desde una tarjeta, el título viaja.
// switchTab sigue siendo inmediato para el resto del código.
function irA(tab, tarjeta) {
  if (!document.startViewTransition || sinMovimiento()) return switchTab(tab);
  const origen = tarjeta?.querySelector('b');
  let destino;
  if (origen) origen.style.viewTransitionName = 'herramienta';
  const transicion = document.startViewTransition(() => {
    if (origen) origen.style.viewTransitionName = '';
    switchTab(tab);
    destino = origen && document.querySelector(`#tab-${tab} .chat-title`);
    if (destino) destino.style.viewTransitionName = 'herramienta';
  });
  transicion.finished.finally(() => { if (destino) destino.style.viewTransitionName = ''; });
}

function alternarMenu() {
  if (esCelular()) {
    document.body.classList.toggle('menu-abierto');
    return;
  }
  const plegado = document.body.classList.toggle('menu-plegado');
  try { localStorage.setItem('menuPlegado', plegado ? '1' : ''); } catch {}
}

function cerrarMenu() {
  document.body.classList.remove('menu-abierto', 'historial-abierto');
}

function alternarHistorial() {
  document.body.classList.toggle(esCelular() ? 'historial-abierto' : 'historial-oculto');
}

function renderInicio() {
  const caja = document.getElementById('inicio');
  if (!caja) return;
  const kpi = (color, icono, titulo, valor, nota) =>
    `<div class="kpi"><div class="sq ${color}">${iconoDe(icono)}</div><div><small>${titulo}</small><strong>${valor}</strong><span>${nota}</span></div></div>`;
  if (!datosListos) {
    caja.innerHTML = esqueleto(3, 'Cargando tu actividad...');
    return;
  }
  const nombres = Object.fromEntries(HERRAMIENTAS.map(h => [h[0], h[1]]));

  caja.innerHTML = `
    <div class="hero">
      <h1>Bienvenido al Asistente de Investigación</h1>
      <p>Universidad de Pamplona · ${new Date().toLocaleDateString('es-CO', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })}</p>
    </div>
    <div class="rejilla">
      ${kpi('vino', 'chat', 'Conversaciones', sessions.length, 'guardadas en el historial')}
      ${kpi('azul', 'citas', 'Citas guardadas', savedCitations.length, 'en APA e IEEE')}
      ${kpi('gris', 'agente', 'Investigaciones', sessions.filter(s => s.tab === 'agente').length, 'hechas con el agente')}
      ${kpi('oro', 'proyectos', 'Proyectos', proyectos.length, 'con instrucciones y archivos')}
    </div>
    <div class="arxiv-card">
      <div class="arxiv-card-title">Actividad reciente</div>
      ${sessions.slice(0, 5).map(s =>
        `<button class="reciente" onclick="restoreSession(${Number(s.id)})">${iconoDe(s.tab || 'chat')}<span>${escapeHtml(s.title || 'Sesión')}</span><span class="chip">${nombres[s.tab] || 'Chat'}</span></button>`
      ).join('') || '<div class="sidebar-empty">Aún no hay actividad. Elige una herramienta para empezar.</div>'}
    </div>`;
}

// Se envuelven las funciones de app.js para no reescribirlas
const cambiarPestana = switchTab;
switchTab = function (tab) {
  cambiarPestana(tab);
  cerrarMenu();
  document.body.classList.toggle('sin-historial', !CON_HISTORIAL.includes(tab));
  if (tab === 'inicio') renderInicio();
  if (tab === 'usuarios') cargarUsuarios();
};

for (const nombre of ['renderSessions', 'renderCitations', 'updateBadge']) {
  const original = window[nombre];
  window[nombre] = function (...args) {
    original(...args);
    if (nombre === 'renderCitations') datosListos = true; // es lo último que carga init()
    if (currentTab === 'inicio') renderInicio();
  };
}

const borrarSesion = deleteSession;
deleteSession = async function (e, id) {
  e.stopPropagation();
  if (await confirmar('No se puede deshacer.', { titulo: '¿Eliminar esta conversación?', aceptar: 'Eliminar' })) await borrarSesion(e, id);
};

const abrirSesion = restoreSession;
restoreSession = async function (id) {
  const tab = sessions.find(s => s.id === id)?.tab || 'chat';
  const carga = abrirSesion(id); // si falla, lo que había en pantalla se conserva
  const silueta = document.createElement('div');
  silueta.className = 'msg';
  silueta.innerHTML = esqueleto(2, 'Abriendo conversación...');
  const caja = document.getElementById('msgs-' + tab);
  hideEmptyState(tab);
  caja?.appendChild(silueta);
  if (caja) caja.scrollTop = caja.scrollHeight;
  try {
    await carga;
  } finally {
    silueta.remove();
    if (!caja?.querySelector('.msg, .agent-step')) showEmptyState(tab);
  }
};

try { if (localStorage.getItem('menuPlegado')) document.body.classList.add('menu-plegado'); } catch {}
switchTab('inicio');

// la animación del menú se activa después de pintar, para que no se mueva al cargar la página
requestAnimationFrame(() => requestAnimationFrame(() => document.body.classList.add('menu-listo')));
