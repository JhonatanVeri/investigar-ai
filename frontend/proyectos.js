// ── PROYECTOS Y DOCUMENTOS ───────────────────────────────────────────────────
let proyectos = [];
let documentos = [];
const marcados = new Set();

async function cargarProyectos() {
  try { proyectos = await pedir('/api/projects'); } catch { return; }
  if (proyectoActivo && !proyectos.some(p => p.id === proyectoActivo)) await elegirProyecto(null);
  pintarSelector();
  pintarProyectos();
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
  document.getElementById('titulo-proyecto').textContent = p ? 'Editar proyecto' : 'Proyecto nuevo';
  document.getElementById('archivos-proyecto').hidden = !p;
  document.getElementById('btn-mover').hidden = !p || !conversacionAbierta;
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
    toast('✓ Proyecto guardado');
    if (nuevo) await editarProyecto(p.id); // queda abierto para subir sus archivos
    else closeModal('proyectos');
  } catch (err) { toast('⚠️ ' + err.message); }
}

async function pintarArchivos() {
  const id = editando;
  let lista = [];
  try { lista = await pedir(`/api/documents?project_id=${id}`); } catch {}
  if (id !== editando) return;
  document.getElementById('lista-archivos').innerHTML = lista.map(d => `<div class="fila-proyecto">
    <span>${escapeHtml(d.name)}</span><small>${Number(d.words)} palabras</small>
    <button type="button" class="arxiv-btn" onclick="quitarArchivo(${Number(d.id)})">Eliminar</button>
  </div>`).join('') || '<div class="sidebar-empty">Sin archivos todavía.</div>';
}

async function quitarArchivo(id) {
  if (!confirm('¿Eliminar este documento?')) return;
  const r = await fetch(`/api/documents/${id}`, { method: 'DELETE' });
  if (!r.ok) return toast('⚠️ No se pudo eliminar');
  await refrescarArchivos();
}

async function refrescarArchivos() {
  await Promise.all([cargarDocumentos(), cargarProyectos()]);
  await pintarArchivos();
}

async function borrarProyecto(id) {
  if (!confirm('¿Eliminar el proyecto? Sus conversaciones, citas y documentos se conservan.')) return;
  const r = await fetch(`/api/projects/${id}`, { method: 'DELETE' });
  if (!r.ok) return toast('⚠️ No se pudo eliminar');
  await cargarProyectos();
}

async function moverConversacion() {
  try {
    await pedir(`/api/sessions/${conversacionAbierta}`, 'PATCH', { project_id: editando });
    await Promise.all([loadSessions(), cargarProyectos()]);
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

async function subirDocumentos(event, proyecto = proyectoActivo) {
  const archivos = [...event.target.files];
  event.target.value = '';
  for (const archivo of archivos) {
    const datos = new FormData();
    datos.append('file', archivo);
    if (proyecto) datos.append('project_id', proyecto);
    toast(`Leyendo ${archivo.name}...`);
    try {
      const r = await fetch('/api/documents', { method: 'POST', body: datos });
      const d = await r.json();
      if (!r.ok) throw new Error(typeof d.detail === 'string' ? d.detail : r.status);
      if (proyecto === proyectoActivo) marcados.add(d.id);
    } catch (e) { toast(`⚠️ ${archivo.name}: ${e.message}`); }
  }
  await Promise.all([cargarDocumentos(), cargarProyectos()]);
}

async function borrarDocumento(event, id) {
  event.preventDefault();
  if (!confirm('¿Eliminar este documento?')) return;
  const r = await fetch(`/api/documents/${id}`, { method: 'DELETE' });
  if (!r.ok) return toast('⚠️ No se pudo eliminar');
  await Promise.all([cargarDocumentos(), cargarProyectos()]);
}

async function contextoDocumentos(pregunta) {
  return pedir('/api/documents/context', 'POST', { ids: [...marcados], pregunta: pregunta.slice(0, 4000) });
}
