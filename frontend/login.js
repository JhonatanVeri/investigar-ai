// ── INICIO DE SESIÓN ─────────────────────────────────────────────────────────
let primeraVez = false;

function mostrarLogin(crear) {
  // las claves propias de quien estaba antes no pasan a la siguiente persona
  sessionStorage.removeItem('ra_gk');
  sessionStorage.removeItem('ra_grk');
  if (document.getElementById('login')) return;
  primeraVez = crear; // solo cambia junto con la pantalla que se ve
  const capa = document.createElement('div');
  capa.id = 'login';
  capa.innerHTML = `<form class="tarjeta-login" onsubmit="enviarLogin(event)">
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

// Tras un restablecimiento la contraseña es temporal: no se puede seguir sin poner una propia
function mostrarCambioObligatorio() {
  const capa = document.createElement('div');
  capa.id = 'login';
  capa.innerHTML = `<form class="tarjeta-login" onsubmit="enviarClaveNueva(event)">
    <div class="marca"><img src="/static/unip_escudo.png" alt=""><b>Universidad de Pamplona</b></div>
    <p class="sistema">Asistente de Investigación Académica</p>
    <h1>Cambia tu contraseña</h1>
    <p class="nota">El administrador te puso una contraseña temporal. Elige una propia de al menos 10 caracteres.</p>
    <input class="modal-input" name="actual" type="password" placeholder="Contraseña temporal" autocomplete="current-password" required>
    <input class="modal-input" name="nueva" type="password" placeholder="Contraseña nueva" autocomplete="new-password" required minlength="10">
    <input class="modal-input" name="repetida" type="password" placeholder="Repite la contraseña nueva" autocomplete="new-password" required>
    <p class="error" id="login-error" role="alert"></p>
    <button class="btn-search" type="submit">Guardar y continuar</button>
    <button class="arxiv-btn" type="button" onclick="cerrarSesion()">Cerrar sesión</button>
  </form>`;
  document.body.appendChild(capa);
  capa.querySelector('input').focus();
}

async function enviarClaveNueva(e) {
  e.preventDefault();
  const { actual, nueva, repetida } = e.target;
  const error = document.getElementById('login-error');
  error.textContent = '';
  if (nueva.value !== repetida.value) return error.textContent = 'Las contraseñas no coinciden';
  try {
    const r = await fetch('/api/auth/clave', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ actual: actual.value, nueva: nueva.value })
    });
    if (r.ok) return location.reload();
    const d = await r.json();
    error.textContent = typeof d.detail === 'string' ? d.detail : 'Revisa los datos';
  } catch {
    error.textContent = 'No se pudo conectar con el servidor';
  }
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

enviarLogin = sinRepetir(enviarLogin);
enviarClaveNueva = sinRepetir(enviarClaveNueva);

// Si la sesión vence en medio del trabajo se vuelve al inicio de sesión. Solo cuenta el 401 de la app:
// el de un proveedor de IA (clave inválida) llega como "error", no como "detail".
const pedirSinVigilar = window.fetch;
window.fetch = async (url, opciones) => {
  const r = await pedirSinVigilar(url, opciones);
  if (r.status === 401 && !String(url).startsWith('/api/auth/')) {
    const d = await r.clone().json().catch(() => ({}));
    if (typeof d.detail === 'string') mostrarLogin(false);
  }
  return r;
};

async function cerrarSesion() {
  await fetch('/api/auth/logout', { method: 'POST' });
  sessionStorage.clear();
  location.reload();
}

// Avatar con nombre y rol; desde ahí se cambia la contraseña y se cierra sesión
function pintarUsuario(nombre, rol) {
  const n = escapeHtml(nombre);
  const corto = escapeHtml(nombre.split('@')[0]);
  const avatar = `<span class="avatar">${escapeHtml(nombre.charAt(0).toUpperCase())}</span>`;
  const caja = document.createElement('div');
  caja.className = 'usuario';
  caja.innerHTML = `<button type="button" class="usuario-boton" aria-haspopup="true" aria-expanded="false">
      <span class="usuario-datos"><b>${corto}</b><small>${rol}</small></span>${avatar}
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
    if (!d.usuario) {
      // una petición sin sesión pudo mostrar antes el ingreso normal: manda el estado del servidor
      document.getElementById('login')?.remove();
      return mostrarLogin(d.primera_vez);
    }
    if (d.cambiar_clave) return mostrarCambioObligatorio();
    cargarProyectos();
    cargarDocumentos();
    pintarUsuario(d.usuario, d.admin ? 'Administrador' : 'Investigador');
    iniciarAyuda(d.usuario, d.admin);
    if (d.admin) {
      document.getElementById('nav-usuarios').hidden = false;
      document.getElementById('grupo-admin').hidden = false;
    }
  } catch {
    mostrarLogin(false);
    document.getElementById('login-error').textContent = 'No hay conexión con la base de datos';
  }
})();
