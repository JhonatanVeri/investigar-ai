// ── PROYECTOS Y DOCUMENTOS ───────────────────────────────────────────────────
let proyectos = [];
let documentos = [];
let errorDocumentos = false;
const MAX_MARCADOS = 20; // tope de /api/documents/context
const marcados = new Set();

async function cargarProyectos() {
  try { proyectos = await pedir('/api/projects'); } catch { return toast('No se pudieron cargar los proyectos'); }
  if (proyectoActivo && !proyectos.some(p => p.id === proyectoActivo)) await elegirProyecto(null);
  pintarSelector();
  pintarProyectos();
  if (currentTab === 'inicio') renderInicio();
}

function pintarSelector() {
  const sel = document.getElementById('sel-proyecto');
  sel.innerHTML = '<option value="">Todos los proyectos</option>' +
    proyectos.map(p => `<option value="${Number(p.id)}">${escapeHtml(p.name)}</option>`).join('');
  sel.value = proyectoActivo || '';
  pintarAviso();
}

async function elegirProyecto(id) {
  proyectoActivo = Number(id) || null;
  try { localStorage.setItem('proyecto', proyectoActivo || ''); } catch {}
  currentSessionId = null;
  for (const t in sesionPorPestana) delete sesionPorPestana[t];
  marcados.clear();
  conversacionAbierta = null;
  for (const tab of ['chat', 'agente', 'hipotesis', 'redactar', 'documentos']) clearMsgs(tab);
  document.getElementById('chat-session-title').textContent = 'Nueva conversación';
  await Promise.all([loadSessions(), loadCitations(), cargarDocumentos()]);
  pintarSelector();
}

let vistaProyectos = 'tarjetas';
try { vistaProyectos = localStorage.getItem('vistaProyectos') || 'tarjetas'; } catch {}
let editando = null;           // proyecto abierto en el formulario
let conversacionAbierta = null; // la que se estaba viendo al entrar a Proyectos

function abrirProyectos() {
  if (currentTab !== 'proyectos') conversacionAbierta = currentSessionId;
  irA('proyectos');
}

function cambiarVista(vista) {
  vistaProyectos = vista;
  try { localStorage.setItem('vistaProyectos', vista); } catch {}
  pintarProyectos();
}

function pintarProyectos() {
  for (const v of ['tarjetas', 'tabla']) document.getElementById('vista-' + v).classList.toggle('active', v === vistaProyectos);
  const caja = document.getElementById('lista-proyectos');
  if (!proyectos.length) {
    caja.innerHTML = '<div class="sidebar-empty">Aún no tienes proyectos. Crea uno para darle instrucciones y archivos propios.</div>';
    return;
  }
  const acciones = p => `<button class="arxiv-btn primary" onclick="entrarProyecto(${Number(p.id)})">Abrir</button>
    <button class="arxiv-btn" onclick="editarProyecto(${Number(p.id)})">Editar</button>
    <button class="arxiv-btn" onclick="borrarProyecto(${Number(p.id)})">Eliminar</button>`;
  if (vistaProyectos === 'tabla') {
    caja.innerHTML = `<div class="tabla-proyectos"><table>
      <thead><tr><th>Proyecto</th><th>Instrucciones</th><th>Conversaciones</th><th>Archivos</th><th>Citas</th><th></th></tr></thead>
      <tbody>${proyectos.map(p => `<tr><td><b>${escapeHtml(p.name)}</b></td><td>${p.instructions ? 'Sí' : 'No'}</td>
        <td>${Number(p.conversaciones)}</td><td>${Number(p.documentos)}</td><td>${Number(p.citas)}</td>
        <td class="acciones">${acciones(p)}</td></tr>`).join('')}</tbody></table></div>`;
    return;
  }
  caja.innerHTML = `<div class="rejilla-proyectos">${proyectos.map(p => `<div class="arxiv-card">
    <div class="arxiv-card-title">${escapeHtml(p.name)}</div>
    <div class="arxiv-card-abstract">${escapeHtml(p.instructions.slice(0, 160)) || '<i>Sin instrucciones</i>'}</div>
    <div class="arxiv-card-meta">${[[p.conversaciones, 'conversación', 'conversaciones'], [p.documentos, 'archivo', 'archivos'], [p.citas, 'cita', 'citas']]
      .map(([n, uno, varios]) => `<span>${Number(n)} ${n === 1 ? uno : varios}</span>`).join('')}</div>
    <div class="arxiv-card-actions">${acciones(p)}</div>
  </div>`).join('')}</div>`;
}

async function entrarProyecto(id) {
  if (id !== proyectoActivo) await elegirProyecto(id);
  irA('chat');
}

async function editarProyecto(id = null) {
  editando = id;
  const p = proyectos.find(x => x.id === id);
  const f = document.getElementById('form-proyecto');
  f.nombre.value = p?.name || '';
  f.instrucciones.value = p?.instructions || '';
  f.plantilla.value = '';
  document.getElementById('titulo-proyecto').textContent = p ? 'Editar proyecto' : 'Proyecto nuevo';
  document.getElementById('archivos-proyecto').hidden = !p;
  if (currentTab !== 'proyectos') conversacionAbierta = currentSessionId;
  // una conversación borrada o de otra vista ya no se ofrece
  document.getElementById('btn-mover').hidden = !p || !sessions.some(s => s.id === conversacionAbierta);
  openModal('proyectos');
  if (p) await pintarArchivos();
}

async function guardarProyecto(e) {
  e.preventDefault();
  const f = e.target;
  const datos = { name: f.nombre.value.trim(), instructions: f.instrucciones.value };
  try {
    const p = await pedir(editando ? `/api/projects/${editando}` : '/api/projects', editando ? 'PATCH' : 'POST', datos);
    const nuevo = !editando;
    await cargarProyectos();
    toast('Proyecto guardado');
    if (nuevo) await editarProyecto(p.id); // queda abierto para subir sus archivos
    else closeModal('proyectos');
  } catch (err) { toast('' + err.message); }
}
guardarProyecto = sinRepetir(guardarProyecto);

async function pintarArchivos() {
  const id = editando;
  let lista;
  try { lista = await pedir(`/api/documents?project_id=${id}`); } catch {}
  if (id !== editando) return;
  if (!lista) {
    document.getElementById('lista-archivos').innerHTML = avisoCarga('los archivos', 'pintarArchivos');
    return;
  }
  document.getElementById('lista-archivos').innerHTML = lista.map(d => `<div class="fila-proyecto">
    <span>${escapeHtml(d.name)}</span><small>${Number(d.words)} palabras</small>
    <button type="button" class="arxiv-btn" onclick="quitarArchivo(${Number(d.id)})">Eliminar</button>
  </div>`).join('') || '<div class="sidebar-empty">Sin archivos todavía.</div>';
}

async function quitarArchivo(id) {
  if (!await confirmar('No se puede deshacer.', { titulo: '¿Eliminar este documento?', aceptar: 'Eliminar' })) return;
  const r = await fetch(`/api/documents/${id}`, { method: 'DELETE' });
  if (!r.ok) return toast('No se pudo eliminar');
  await refrescarArchivos();
}

async function refrescarArchivos() {
  await Promise.all([cargarDocumentos(), cargarProyectos()]);
  await pintarArchivos();
}

async function borrarProyecto(id) {
  if (!await confirmar('Sus conversaciones, citas y documentos se conservan.', { titulo: '¿Eliminar el proyecto?', aceptar: 'Eliminar' })) return;
  const r = await fetch(`/api/projects/${id}`, { method: 'DELETE' });
  if (!r.ok) return toast('No se pudo eliminar');
  await cargarProyectos();
}

async function moverConversacion() {
  try {
    await pedir(`/api/sessions/${conversacionAbierta}`, 'PATCH', { project_id: editando });
    await Promise.all([loadSessions(), cargarProyectos()]);
    closeModal('proyectos');
    toast('Conversación movida');
  } catch (e) { toast('' + e.message); }
}

// ── Documentos ──
async function cargarDocumentos() {
  try {
    documentos = await pedir(conProyecto('/api/documents'));
    errorDocumentos = false;
  } catch {
    errorDocumentos = true;
    return pintarDocumentos();
  }
  for (const id of [...marcados]) if (!documentos.some(d => d.id === id)) marcados.delete(id);
  pintarDocumentos();
}

function pintarDocumentos() {
  const caja = document.getElementById('lista-documentos');
  if (errorDocumentos) {
    caja.innerHTML = avisoCarga('los documentos', 'cargarDocumentos');
    return;
  }
  caja.innerHTML = documentos.map(d => `<label class="doc-chip">
    <input type="checkbox" ${marcados.has(d.id) ? 'checked' : ''} onchange="marcarDocumento(${Number(d.id)}, this.checked)">
    <span>${escapeHtml(d.name)}</span><small>${Number(d.words)} palabras</small>
    <button type="button" onclick="borrarDocumento(event, ${Number(d.id)})" title="Eliminar">${icono('cerrar')}</button>
  </label>`).join('') || '<span class="sidebar-empty">Sube tus PDF, Word o TXT para preguntar sobre ellos.</span>';
}

function marcarDocumento(id, si) {
  if (si && marcados.size >= MAX_MARCADOS) {
    toast(`Máximo ${MAX_MARCADOS} documentos por pregunta`);
    return pintarDocumentos();
  }
  si ? marcados.add(id) : marcados.delete(id);
}

// Deja a la vista qué archivo se está leyendo
function marcarSubida(nombre) {
  for (const boton of document.querySelectorAll('[data-subir]')) {
    boton.disabled = Boolean(nombre);
    boton.innerHTML = nombre ? `${icono('reloj')} Leyendo ${escapeHtml(nombre)}…` : `${icono('adjunto')} ${boton.dataset.subir}`;
  }
}

function avisarPaginasVacias(paginas) {
  if (paginas?.length) toast(`Atención: ${paginas.length} página(s) sin texto (¿escaneadas?) no se leyeron: ${paginas.slice(0, 8).join(', ')}`);
}

async function subirDocumentos(event, proyecto = proyectoActivo) {
  const archivos = [...event.target.files];
  event.target.value = '';
  for (const archivo of archivos) {
    const datos = new FormData();
    datos.append('file', archivo);
    if (proyecto) datos.append('project_id', proyecto);
    toast(`Leyendo ${archivo.name}... (un PDF escaneado puede tardar más de un minuto)`);
    marcarSubida(archivo.name);
    try {
      const r = await fetch('/api/documents', { method: 'POST', body: datos });
      const d = await r.json();
      if (!r.ok) throw new Error(typeof d.detail === 'string' ? d.detail : r.status);
      if (proyecto === proyectoActivo && marcados.size < MAX_MARCADOS) marcados.add(d.id);
      avisarPaginasVacias(d.paginas_sin_texto);
    } catch (e) { toast(`${archivo.name}: ${e.message}`); }
    marcarSubida(null);
    await Promise.all([cargarDocumentos(), cargarProyectos()]); // cada archivo aparece al terminar
    if (editando) await pintarArchivos();
  }
}

async function borrarDocumento(event, id) {
  event.preventDefault();
  if (!await confirmar('No se puede deshacer.', { titulo: '¿Eliminar este documento?', aceptar: 'Eliminar' })) return;
  const r = await fetch(`/api/documents/${id}`, { method: 'DELETE' });
  if (!r.ok) return toast('No se pudo eliminar');
  await Promise.all([cargarDocumentos(), cargarProyectos()]);
}

async function contextoDocumentos(pregunta) {
  return pedir('/api/documents/context', 'POST', { ids: [...marcados], pregunta: pregunta.slice(0, 4000) });
}

// ── Aviso de lo que está usando la IA ──
const PESTANAS_CON_PROYECTO = ['chat', 'agente', 'deepsearch', 'hipotesis', 'redactar', 'documentos'];

function pintarAviso() {
  const caja = document.getElementById('aviso-proyecto');
  const id = sessions.find(s => s.id === currentSessionId)?.project_id ?? proyectoActivo;
  const p = proyectos.find(x => x.id === id);
  caja.hidden = !p || !PESTANAS_CON_PROYECTO.includes(currentTab);
  if (caja.hidden) return;
  const usa = [p.instructions && 'instrucciones',
    currentTab !== 'documentos' && currentTab !== 'deepsearch' && p.documentos &&
      `${Number(p.documentos)} ${p.documentos === 1 ? 'archivo' : 'archivos'}`].filter(Boolean);
  caja.innerHTML = `<span>Proyecto <b>${escapeHtml(p.name)}</b> · ${usa.length ? 'usando ' + usa.join(' y ') : 'sin instrucciones ni archivos'}</span>
    <button type="button" onclick="editarProyecto(${Number(p.id)})">Editar</button>`;
}

// renderSessions se llama al cambiar de pestaña, abrir o crear una conversación
const pintarSesiones = renderSessions;
renderSessions = function (...args) {
  pintarSesiones(...args);
  pintarAviso();
};

// ── Plantillas ──
const PLANTILLAS = {
  tesis: 'Eres mi asesor de tesis. Responde en español y en formato APA 7. Cuestiona mis argumentos, señala vacíos metodológicos y propón el siguiente paso concreto. No inventes referencias.',
  redaccion: 'Eres revisor de redacción académica. Corrige claridad, coherencia, ortografía y tono formal sin cambiar mis ideas. Muestra cada cambio importante y explica por qué.',
  literatura: 'Ayúdame con la revisión de literatura. Organiza los hallazgos por tema, compara autores, métodos y resultados, y señala contradicciones y vacíos. Indica qué afirmación viene de qué fuente y no inventes referencias.',
  metodologia: 'Eres metodólogo de investigación. Antes de responder, identifica el enfoque, el diseño, las variables y la muestra. Señala sesgos y amenazas a la validez y sugiere cómo corregirlos.'
};

async function usarPlantilla(sel) {
  const campo = sel.form.instrucciones;
  if (!PLANTILLAS[sel.value]) return;
  if (campo.value.trim() && !await confirmar('Se perderá lo que escribiste.', { titulo: '¿Reemplazar las instrucciones?', aceptar: 'Reemplazar', peligro: false })) return;
  campo.value = PLANTILLAS[sel.value];
}

// ── Citas que se pueden abrir ──
// algunos modelos usan 【 】 en vez de [ ]
const CITA = /[[【]([^[\]【】;\n]+?\.(?:pdf|docx|txt))(?:,\s*(?:p|pág|página)\.?\s*(\d+))?(?:†[^\]】]*)?[\]】]/gi;

function enlazarFuentes(html) {
  if (!html.includes('[') && !html.includes('【')) return html;
  const molde = document.createElement('template');
  molde.innerHTML = html;
  const recorrido = document.createTreeWalker(molde.content, NodeFilter.SHOW_TEXT);
  const nodos = [];
  while (recorrido.nextNode()) nodos.push(recorrido.currentNode);
  for (const nodo of nodos) {
    if (nodo.parentElement?.closest('a, pre')) continue;
    const texto = nodo.nodeValue;
    const trozos = [];
    let desde = 0;
    for (const m of texto.matchAll(CITA)) {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'cita-fuente';
      b.dataset.doc = m[1];
      b.dataset.pagina = m[2] || 1;
      b.textContent = m[0];
      trozos.push(texto.slice(desde, m.index), b);
      desde = m.index + m[0].length;
    }
    if (!trozos.length) continue;
    // hay modelos que escriben la fuente como `código`
    const codigo = nodo.parentElement?.closest('code');
    if (!codigo) nodo.replaceWith(...trozos, texto.slice(desde));
    else if (codigo.textContent.trim() === trozos[1].textContent) codigo.replaceWith(trozos[1]);
  }
  return molde.innerHTML;
}

const palabrasDe = t => new Set((t.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').match(/[a-z0-9]{4,}/g)) || []);

// Marca la frase de la página que más se parece al párrafo que la cita
function resaltar(texto, parrafo) {
  const buscadas = palabrasDe(parrafo);
  const frases = texto.split(/(?<=[.!?])\s+|\n+/).filter(f => f.trim());
  let mejor = -1, puntos = 1;
  frases.forEach((f, i) => {
    const n = [...palabrasDe(f)].filter(p => buscadas.has(p)).length;
    if (n > puntos) { puntos = n; mejor = i; }
  });
  return frases.map((f, i) => i === mejor ? `<mark>${escapeHtml(f)}</mark>` : escapeHtml(f)).join(' ');
}

document.addEventListener('click', async e => {
  const b = e.target.closest?.('.cita-fuente');
  if (!b) return;
  const parrafo = b.closest('p, li, td')?.textContent.replace(CITA, ' ') || '';
  try {
    const d = await pedir('/api/documents/pagina?' + new URLSearchParams({ nombre: b.dataset.doc, pagina: b.dataset.pagina }));
    document.getElementById('titulo-fuente').textContent = d.total > 1 ? `${d.name} · página ${d.page} de ${d.total}` : d.name;
    document.getElementById('texto-fuente').innerHTML = resaltar(d.text, parrafo);
    openModal('fuente');
    document.querySelector('#texto-fuente mark')?.scrollIntoView({ block: 'center' });
  } catch (err) { toast('' + err.message); }
});

// ── Conversación a Word ──
function wordConversacion(tab) {
  const mensajes = histories[tab] || [];
  if (!mensajes.some(m => m.role === 'assistant')) return toast('No hay conversación para exportar');
  const markdown = mensajes.map(m => m.role === 'assistant' ? m.content
    : `## ${m.content.replace(/^OBJETIVO DE INVESTIGACIÓN: /, '').replace(/\s+/g, ' ')}`).join('\n\n');
  if (markdown.length > 200000) return toast('La conversación es demasiado larga para Word');
  descargarWord({ markdown }, 'conversacion.docx');
}