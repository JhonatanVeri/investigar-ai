// ── INICIO DE SESIÓN ─────────────────────────────────────────────────────────
let primeraVez = false;

function mostrarLogin(crear) {
  primeraVez = crear;
  if (document.getElementById('login')) return;
  const capa = document.createElement('div');
  capa.id = 'login';
  // La pantalla es la casona de la universidad: el formulario es su portón
  const ventana = lado => `<div class="ventana ${lado}"><i class="reja"></i></div>`;
  capa.innerHTML = `<div class="fachada" aria-hidden="true">
    <div class="tejado"></div>
    <div class="balcon"></div>
    <div class="farol izq"></div><div class="farol der"></div>
    ${ventana('izq')}${ventana('der')}
    <div class="matera izq"></div><div class="matera der"></div>
    <div class="anden"></div>
  </div>
  <form class="tarjeta-login" onsubmit="enviarLogin(event)">
    <div class="marca"><img src="/static/unip_escudo.png" alt=""><b>Universidad de Pamplona</b></div>
    <p class="sistema">Asistente de Investigación Académica</p>
    <h1>${crear ? 'Crea tu cuenta' : 'Bienvenido(a)'}</h1>
    <p class="nota">${crear ? 'Será la cuenta principal y conservará tu historial actual. La contraseña debe tener al menos 10 caracteres.' : 'Ingresa con tu usuario y contraseña.'}</p>
    <input class="modal-input" id="login-usuario" placeholder="Usuario" autocomplete="username" required minlength="3">
    <input class="modal-input" id="login-clave" type="password" placeholder="Contraseña" autocomplete="${crear ? 'new-password' : 'current-password'}" required ${crear ? 'minlength="10"' : ''}>
    <p class="error" id="login-error" role="alert"></p>
    <button class="btn-search" type="submit">${crear ? 'Crear cuenta' : 'Iniciar sesión'}</button>
  </form>`;
  document.body.appendChild(capa);
  document.getElementById('login-usuario').focus();
}

async function enviarLogin(e) {
  e.preventDefault();
  const error = document.getElementById('login-error');
  error.textContent = '';
  try {
    const r = await fetch(`/api/auth/${primeraVez ? 'registro' : 'login'}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        usuario: document.getElementById('login-usuario').value,
        clave: document.getElementById('login-clave').value
      })
    });
    if (r.ok) return location.reload();
    const d = await r.json();
    error.textContent = typeof d.detail === 'string' ? d.detail : 'Revisa los datos';
  } catch {
    error.textContent = 'No se pudo conectar con el servidor';
  }
}

async function cerrarSesion() {
  await fetch('/api/auth/logout', { method: 'POST' });
  sessionStorage.clear();
  location.reload();
}

// Avatar con nombre y rol; desde ahí se cambia la contraseña y se cierra sesión
function pintarUsuario(nombre, rol) {
  const n = escapeHtml(nombre);
  const avatar = `<span class="avatar">${escapeHtml(nombre.charAt(0).toUpperCase())}</span>`;
  const caja = document.createElement('div');
  caja.className = 'usuario';
  caja.innerHTML = `<button type="button" class="usuario-boton" aria-haspopup="true" aria-expanded="false">
      <span class="usuario-datos"><b>${n}</b><small>${rol}</small></span>${avatar}
    </button>
    <div class="usuario-menu" hidden>
      <div class="usuario-ficha">${avatar}<b>${n}</b><small>${rol}</small></div>
      <div class="usuario-acciones">
        <button type="button" data-accion="clave">${icono('llave')}Contraseña</button>
        <button type="button" data-accion="ia">${icono('ia')}Claves de IA</button>
        <button type="button" data-accion="salir" class="salir">${icono('salir')}Cerrar sesión</button>
      </div>
    </div>`;
  const boton = caja.querySelector('.usuario-boton');
  const menu = caja.querySelector('.usuario-menu');
  const mostrar = si => { menu.hidden = !si; boton.setAttribute('aria-expanded', si); };
  boton.onclick = () => mostrar(menu.hidden);
  menu.onclick = e => {
    const accion = e.target.closest('[data-accion]')?.dataset.accion;
    if (!accion) return;
    mostrar(false);
    ({ clave: () => abrirClave(), ia: () => openModal('config'), salir: cerrarSesion })[accion]();
  };
  document.addEventListener('mousedown', e => { if (!caja.contains(e.target)) mostrar(false); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape') mostrar(false); });
  document.querySelector('.nav-right').append(caja);
}

(async () => {
  try {
    const r = await fetch('/api/auth/estado');
    if (!r.ok) throw new Error();
    const d = await r.json();
    if (!d.usuario) return mostrarLogin(d.primera_vez);
    cargarProyectos();
    cargarDocumentos();
    pintarUsuario(d.usuario, d.admin ? 'Administrador' : 'Investigador');
    if (d.admin) {
      document.getElementById('nav-usuarios').hidden = false;
      document.getElementById('grupo-admin').hidden = false;
    }
  } catch {
    mostrarLogin(false);
    document.getElementById('login-error').textContent = 'No hay conexión con la base de datos';
  }
})();
