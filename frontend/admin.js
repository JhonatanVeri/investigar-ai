// ── USUARIOS Y CONTRASEÑAS ───────────────────────────────────────────────────
let usuarios = [];
let claveDe = null; // null = la propia

async function pedir(url, metodo = 'GET', cuerpo) {
  const r = await fetch(url, {
    method: metodo,
    headers: cuerpo ? { 'Content-Type': 'application/json' } : {},
    body: cuerpo ? JSON.stringify(cuerpo) : undefined
  });
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof d.detail === 'string' ? d.detail : 'Revisa los datos');
  return d;
}

async function cargarUsuarios() {
  const caja = document.getElementById('lista-usuarios');
  caja.innerHTML = esqueleto(2, 'Cargando usuarios...');
  try {
    usuarios = await pedir('/api/admin/usuarios');
    caja.innerHTML = usuarios.map(u => `<div class="citation-card fila-usuario">
      <div><b>${escapeHtml(u.usuario)}</b>
        <span class="chip">${u.admin ? 'Administrador' : 'Usuario'}</span>
        ${u.activo ? '' : '<span class="chip inactivo">Desactivado</span>'}
        <div class="arxiv-card-meta">${Number(u.conversaciones)} ${u.conversaciones === 1 ? 'conversación' : 'conversaciones'} · ${Number(u.consultas_hoy)} consultas hoy · último ingreso: ${u.ultimo_ingreso ? new Date(u.ultimo_ingreso).toLocaleString('es-CO', { dateStyle: 'short', timeStyle: 'short' }) : 'nunca'}</div>
      </div>
      ${u.yo ? '' : u.admin ? `<div class="arxiv-card-actions">
        <button class="arxiv-btn" onclick="cambiarRol(${Number(u.id)})">Quitar administrador</button>
      </div>` : `<div class="arxiv-card-actions">
        ${u.activo ? `<button class="arxiv-btn" onclick="cambiarRol(${Number(u.id)})">Hacer administrador</button>` : ''}
        <button class="arxiv-btn" onclick="abrirClave(${Number(u.id)})">Restablecer contraseña</button>
        <button class="arxiv-btn" onclick="activarUsuario(${Number(u.id)})">${u.activo ? 'Desactivar' : 'Activar'}</button>
        <button class="arxiv-btn" onclick="eliminarUsuario(${Number(u.id)})">Eliminar</button>
      </div>`}
    </div>`).join('');
  } catch (e) {
    caja.innerHTML = `<div class="sidebar-empty">${icono('alerta')} ${escapeHtml(e.message)}</div>`;
  }
}

async function crearUsuario(e) {
  e.preventDefault();
  const form = e.target;
  try {
    await pedir('/api/admin/usuarios', 'POST', { usuario: form.usuario.value, clave: form.clave.value });
    form.reset();
    toast('Usuario creado');
    cargarUsuarios();
  } catch (err) { toast('' + err.message); }
}

async function cambiarRol(id) {
  const u = usuarios.find(x => x.id === id);
  if (!u) return;
  const si = !u.admin;
  if (!await confirmar(si ? 'Podrá crear, desactivar y eliminar cuentas, restablecer contraseñas y quitarte el rol.' : 'Dejará de gestionar usuarios; sus datos se conservan.',
    { titulo: si ? `¿Hacer administrador a ${u.usuario}?` : `¿Quitar el rol a ${u.usuario}?`, aceptar: si ? 'Hacer administrador' : 'Quitar rol', peligro: false })) return;
  try {
    await pedir(`/api/admin/usuarios/${id}`, 'PATCH', { admin: si });
    toast(si ? 'Rol asignado' : 'Rol retirado');
    cargarUsuarios();
  } catch (e) { toast('' + e.message); }
}

async function activarUsuario(id) {
  const u = usuarios.find(x => x.id === id);
  if (!u) return;
  if (u.activo && !await confirmar('No podrá ingresar; sus datos se conservan.', { titulo: `¿Desactivar a ${u.usuario}?`, aceptar: 'Desactivar', peligro: false })) return;
  try {
    await pedir(`/api/admin/usuarios/${id}`, 'PATCH', { activo: !u.activo });
    cargarUsuarios();
  } catch (e) { toast('' + e.message); }
}

async function eliminarUsuario(id) {
  const u = usuarios.find(x => x.id === id);
  if (!u || !await confirmar('Se borran sus conversaciones, proyectos, documentos y citas. No se puede deshacer.',
    { titulo: `¿Eliminar a ${u.usuario}?`, aceptar: 'Eliminar' })) return;
  try {
    await pedir(`/api/admin/usuarios/${id}`, 'DELETE');
    toast('Usuario eliminado');
    cargarUsuarios();
  } catch (e) { toast('' + e.message); }
}

function abrirClave(id = null) {
  claveDe = id;
  const form = document.getElementById('form-clave');
  form.reset();
  const propia = id === null;
  document.getElementById('clave-titulo').textContent = propia
    ? 'Cambiar mi contraseña'
    : `Nueva contraseña para ${usuarios.find(u => u.id === id)?.usuario || ''}`;
  form.actual.hidden = !propia;
  form.actual.required = propia;
  openModal('clave');
}

async function guardarClave(e) {
  e.preventDefault();
  const { actual, nueva, repetida } = e.target;
  if (nueva.value !== repetida.value) return toast('Las contraseñas no coinciden');
  try {
    if (claveDe === null) await pedir('/api/auth/clave', 'POST', { actual: actual.value, nueva: nueva.value });
    else await pedir(`/api/admin/usuarios/${claveDe}`, 'PATCH', { clave: nueva.value });
    e.target.reset();
    closeModal('clave');
    toast(claveDe === null ? 'Contraseña cambiada' : 'Contraseña cambiada: deberá poner una propia al ingresar');
  } catch (err) { toast('' + err.message); }
}

crearUsuario = sinRepetir(crearUsuario);
guardarClave = sinRepetir(guardarClave);
