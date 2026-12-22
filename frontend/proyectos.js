// ── PROYECTOS Y DOCUMENTOS ───────────────────────────────────────────────────
let proyectos = [];
let documentos = [];
const marcados = new Set();

async function cargarProyectos() {
  try { proyectos = await pedir('/api/projects'); } catch { return; }
  if (proyectoActivo && !proyectos.some(p => p.id === proyectoActivo)) await elegirProyecto(null);
  pintarSelector();
}

function pintarSelector() {
  const sel = document.getElementById('sel-proyecto');
  sel.innerHTML = '<option value="">Todos los proyectos</option>' +
    proyectos.map(p => `<option value="${Number(p.id)}">${escapeHtml(p.name)}</option>`).join('');
  sel.value = proyectoActivo || '';
}

async function elegirProyecto(id) {
  proyectoActivo = Number(id) || null;
  try { localStorage.setItem('proyecto', proyectoActivo || ''); } catch {}
  currentSessionId = null;
  for (const t in sesionPorPestana) delete sesionPorPestana[t];
  marcados.clear();
  for (const tab of ['chat', 'agente', 'hipotesis', 'redactar', 'documentos']) clearMsgs(tab);
  document.getElementById('chat-session-title').textContent = 'Nueva conversación';
  await Promise.all([loadSessions(), loadCitations(), cargarDocumentos()]);
  pintarSelector();
}

function abrirProyectos() {
  pintarProyectos();
  openModal('proyectos');
}

function pintarProyectos() {
  document.getElementById('lista-proyectos').innerHTML = proyectos.map(p => `<div class="fila-proyecto">
    <span>${escapeHtml(p.name)}</span>
    <button class="arxiv-btn" onclick="renombrarProyecto(${Number(p.id)})">Renombrar</button>
    <button class="arxiv-btn" onclick="borrarProyecto(${Number(p.id)})">Eliminar</button>
  </div>`).join('') || '<div class="sidebar-empty">Aún no tienes proyectos.</div>';
  const actual = proyectos.find(p => p.id === proyectoActivo);
  const mover = document.getElementById('btn-mover');
  mover.hidden = !currentSessionId;
  mover.textContent = actual ? `Mover la conversación abierta a «${actual.name}»` : 'Quitar la conversación abierta de su proyecto';
}

async function crearProyecto(e) {
  e.preventDefault();
  const campo = e.target.nombre;
  try {
    const p = await pedir('/api/projects', 'POST', { name: campo.value });
    campo.value = '';
    await cargarProyectos();
    await elegirProyecto(p.id);
    pintarProyectos();
    toast('✓ Proyecto creado');
  } catch (err) { toast('⚠️ ' + err.message); }
}

async function renombrarProyecto(id) {
  const nombre = prompt('Nuevo nombre', proyectos.find(p => p.id === id)?.name || '')?.trim();
  if (!nombre) return;
  try {
    await pedir(`/api/projects/${id}`, 'PATCH', { name: nombre });
    await cargarProyectos();
    pintarProyectos();
  } catch (e) { toast('⚠️ ' + e.message); }
}

async function borrarProyecto(id) {
  if (!confirm('¿Eliminar el proyecto? Sus conversaciones, citas y documentos se conservan.')) return;
  const r = await fetch(`/api/projects/${id}`, { method: 'DELETE' });
  if (!r.ok) return toast('⚠️ No se pudo eliminar');
  await cargarProyectos();
  pintarProyectos();
}

async function moverConversacion() {
  try {
    await pedir(`/api/sessions/${currentSessionId}`, 'PATCH', { project_id: proyectoActivo });
    await loadSessions();
    closeModal('proyectos');
    toast('✓ Conversación movida');
  } catch (e) { toast('⚠️ ' + e.message); }
}

// ── Documentos ──
async function cargarDocumentos() {
  try { documentos = await pedir(conProyecto('/api/documents')); } catch { documentos = []; }
  for (const id of [...marcados]) if (!documentos.some(d => d.id === id)) marcados.delete(id);
  pintarDocumentos();
}

function pintarDocumentos() {
  const caja = document.getElementById('lista-documentos');
  caja.innerHTML = documentos.map(d => `<label class="doc-chip">
    <input type="checkbox" ${marcados.has(d.id) ? 'checked' : ''} onchange="marcarDocumento(${Number(d.id)}, this.checked)">
    <span>${escapeHtml(d.name)}</span><small>${Number(d.words)} palabras</small>
    <button type="button" onclick="borrarDocumento(event, ${Number(d.id)})" title="Eliminar">✕</button>
  </label>`).join('') || '<span class="sidebar-empty">Sube tus PDF, Word o TXT para preguntar sobre ellos.</span>';
}

function marcarDocumento(id, si) {
  si ? marcados.add(id) : marcados.delete(id);
}

async function subirDocumentos(event) {
  const archivos = [...event.target.files];
  event.target.value = '';
  for (const archivo of archivos) {
    const datos = new FormData();
    datos.append('file', archivo);
    if (proyectoActivo) datos.append('project_id', proyectoActivo);
    toast(`Leyendo ${archivo.name}...`);
    try {
      const r = await fetch('/api/documents', { method: 'POST', body: datos });
      const d = await r.json();
      if (!r.ok) throw new Error(typeof d.detail === 'string' ? d.detail : r.status);
      marcados.add(d.id);
    } catch (e) { toast(`⚠️ ${archivo.name}: ${e.message}`); }
  }
  await cargarDocumentos();
}

async function borrarDocumento(event, id) {
  event.preventDefault();
  if (!confirm('¿Eliminar este documento?')) return;
  const r = await fetch(`/api/documents/${id}`, { method: 'DELETE' });
  if (!r.ok) return toast('⚠️ No se pudo eliminar');
  await cargarDocumentos();
}

async function contextoDocumentos(pregunta) {
  return pedir('/api/documents/context', 'POST', { ids: [...marcados], pregunta: pregunta.slice(0, 4000) });
}
