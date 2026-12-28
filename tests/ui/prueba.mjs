// Prueba de interfaz en un navegador real, sin dependencias:  node tests/ui/prueba.mjs
// Necesita PostgreSQL y Chrome o Edge (la variable NAVEGADOR indica otra ruta). Node 22 o superior.
import { spawn } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const PUERTO = 8765, APP = `http://127.0.0.1:${PUERTO}/`;
const CLAVE = 'clave-de-prueba-1', TEMPORAL = 'temporal-12345', PROPIA = 'mi-clave-nueva-1';
const aqui = dirname(fileURLToPath(import.meta.url));
const dormir = ms => new Promise(r => setTimeout(r, ms));

const navegador = [process.env.NAVEGADOR,
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  '/usr/bin/google-chrome', '/usr/bin/chromium',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'].find(r => r && existsSync(r));
if (!navegador) throw new Error('No se encontró Chrome ni Edge: indica la ruta en NAVEGADOR');

async function esperar(que, condicion, ms = 15000) {
  const fin = Date.now() + ms;
  while (Date.now() < fin) {
    if (await condicion().catch(() => false)) return;
    await dormir(200);
  }
  throw new Error(`No se cumplió: ${que}`);
}

const perfil = mkdtempSync(join(tmpdir(), 'investigar-ui-'));
const servidor = spawn(process.env.PYTHON || 'python', [join(aqui, 'servidor.py'), String(PUERTO)], { stdio: ['ignore', 'inherit', 'inherit'] });
const proceso = spawn(navegador, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${perfil}`,
  '--window-size=1366,800', ...(process.env.CI ? ['--no-sandbox'] : []), 'about:blank'], { stdio: 'ignore' });
const errores = [];

try {
  await esperar('el servidor responde', async () => (await fetch(APP + 'health')).ok, 30000);
  const archivo = join(perfil, 'DevToolsActivePort');
  await esperar('el navegador arranca', async () => readFileSync(archivo, 'utf8').includes('\n'), 30000);
  const puertoCdp = readFileSync(archivo, 'utf8').split('\n')[0];
  const pagina = (await (await fetch(`http://127.0.0.1:${puertoCdp}/json`)).json()).find(t => t.type === 'page');
  const ws = new WebSocket(pagina.webSocketDebuggerUrl);
  await new Promise((r, x) => { ws.onopen = r; ws.onerror = x; });

  let n = 0;
  const pendientes = {};
  ws.onmessage = e => {
    const m = JSON.parse(e.data);
    pendientes[m.id]?.(m);
    if (m.method === 'Runtime.exceptionThrown') errores.push(m.params.exceptionDetails.exception?.description);
  };
  const cdp = (method, params = {}) => new Promise(r => { pendientes[++n] = r; ws.send(JSON.stringify({ id: n, method, params })); });
  const js = async expression => {
    const m = await cdp('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
    if (m.result.exceptionDetails) throw new Error(m.result.exceptionDetails.exception?.description);
    return m.result.result.value;
  };
  const ver = (que, expresion) => esperar(que, () => js(expresion));
  const paso = nombre => console.log('ok', nombre);
  const escribir = (selector, valor) => js(`document.querySelector(${JSON.stringify(selector)}).value=${JSON.stringify(valor)};1`);
  const pulsar = selector => js(`document.querySelector(${JSON.stringify(selector)}).click();1`);
  const tecla = (selector, key) => js(`document.querySelector(${JSON.stringify(selector)}).dispatchEvent(new KeyboardEvent('keydown',{key:'${key}',bubbles:true}));1`);
  const listo = () => ver('la app carga con sesión', `!!document.querySelector('.usuario-boton') && !document.getElementById('login')`);
  async function ingresar(usuario, clave) {
    await ver('pantalla de ingreso', `!!document.getElementById('login-usuario')`);
    await js(`localStorage.setItem('tutorialVisto:${usuario}','1');1`);
    await escribir('#login-usuario', usuario);
    await escribir('#login-clave', clave);
    await pulsar('#login button[type=submit]');
  }
  async function salir() {
    await js('cerrarSesion();1');
    await ver('vuelve el ingreso', `!!document.getElementById('login-usuario')`);
  }
  // la lista se vuelve a cargar tras cada cambio: se espera a que la fila y el botón existan
  const boton = (usuario, texto) => ver(`botón «${texto}» de ${usuario}`, `(() => {
    const b = [...document.querySelectorAll('.fila-usuario')].filter(f => f.querySelector('b').textContent === '${usuario}')
      .flatMap(f => [...f.querySelectorAll('button')]).find(x => x.textContent === '${texto}');
    b?.click();
    return !!b;
  })()`);

  await cdp('Runtime.enable');
  await cdp('Page.navigate', { url: APP });
  await ver('una instalación nueva ofrece crear la cuenta', `document.querySelector('#login h1')?.textContent === 'Crea tu cuenta'`);
  await ingresar('ana', CLAVE);
  await listo();
  paso('crear la primera cuenta');

  await js(`switchTab('chat');1`);
  await escribir('#input-chat', 'una pregunta');
  await tecla('#input-chat', 'Enter');
  await ver('aparece la respuesta', `document.getElementById('msgs-chat').innerText.includes('RESPUESTA SIMULADA')`);
  await ver('la conversación queda guardada', `fetch('/api/sessions/' + currentSessionId + '/messages').then(r => r.json()).then(m => m.length === 2)`);
  paso('preguntar en el chat y guardar la conversación');

  await cdp('Page.reload');
  await listo();
  await js(`switchTab('chat');1`);
  await ver('el historial la muestra', `!!document.querySelector('.session-item')`);
  await tecla('.session-item', 'Enter');
  await ver('se abre con el teclado', `document.getElementById('msgs-chat').innerText.includes('RESPUESTA SIMULADA')`);
  paso('abrir el historial con el teclado');

  await js(`switchTab('agente');1`);
  await escribir('#input-agente', 'agentes de investigación');
  await tecla('#input-agente', 'Enter');
  await ver('el agente termina y verifica', `document.getElementById('msgs-agente').innerText.includes('1 de 1 referencias')`);
  if (await js(`document.querySelectorAll('#msgs-agente .agent-step.done').length`) !== 4) throw new Error('El agente no completó sus cuatro etapas');
  paso('el agente planifica, busca, redacta y verifica');

  await escribir('#input-agente', 'un tema sin web');
  await tecla('#input-agente', 'Enter');
  await ver('sigue con arXiv y lo avisa', `[...document.querySelectorAll('#msgs-agente .msg-bubble')].at(-1).innerText.includes('búsqueda web no estuvo disponible') && !ocupado.has('agente')`);
  paso('el agente sigue sin búsqueda web y lo dice');

  await js(`switchTab('deepsearch');1`);
  await escribir('#gemini-query', 'otro tema sin web');
  await tecla('#gemini-query', 'Enter');
  await ver('Deep Search usa fuentes académicas', `['búsqueda web no estuvo disponible', 'Simulated agents for research', 'Simulated journal work']
    .every(x => document.getElementById('deepsearch-results').innerText.includes(x))`);
  paso('Deep Search sin búsqueda web usa arXiv y Crossref');

  await js(`openModal('config');1`);
  await ver('la ventana abre', `!!document.querySelector('.overlay.open')`);
  await tecla('body', 'Escape');
  await ver('Esc la cierra', `!document.querySelector('.overlay.open')`);
  paso('cerrar una ventana con Esc');

  await js(`irA('usuarios');1`);
  await escribir('.form-usuario [name=usuario]', 'beto');
  await escribir('.form-usuario [name=clave]', CLAVE);
  await pulsar('.form-usuario button[type=submit]');
  await ver('aparece el usuario', `document.getElementById('lista-usuarios').innerText.includes('beto')`);
  paso('crear un usuario');

  await boton('beto', 'Hacer administrador');
  await ver('pide confirmación', `!!document.querySelector('dialog.dialogo')`);
  await pulsar('dialog.dialogo [value=si]');
  await ver('beto es administrador', `document.getElementById('lista-usuarios').innerText.includes('Quitar administrador')`);
  await boton('beto', 'Quitar administrador');
  await pulsar('dialog.dialogo [value=si]');
  await ver('deja de serlo', `document.getElementById('lista-usuarios').innerText.includes('Hacer administrador')`);
  paso('dar y quitar el rol de administrador');

  await boton('beto', 'Restablecer contraseña');
  await escribir('#form-clave [name=nueva]', TEMPORAL);
  await escribir('#form-clave [name=repetida]', TEMPORAL);
  await pulsar('#form-clave button[type=submit]');
  await ver('se guarda', `!document.querySelector('.overlay.open')`);
  await salir();
  await ingresar('beto', TEMPORAL);
  await ver('exige cambiarla', `!!document.querySelector('#login [name=repetida]')`);
  if (await js(`fetch('/api/sessions').then(r => r.status)`) !== 403) throw new Error('Con la contraseña temporal se puede usar la app');
  await escribir('#login [name=actual]', TEMPORAL);
  await escribir('#login [name=nueva]', PROPIA);
  await escribir('#login [name=repetida]', PROPIA);
  await pulsar('#login button[type=submit]');
  await listo();
  paso('cambiar la contraseña temporal antes de entrar');

  if (errores.length) throw new Error('Errores de JavaScript:\n' + errores.join('\n'));
  console.log('Interfaz correcta');
} catch (e) {
  console.error('FALLA:', e.message, errores.length ? '\n' + errores.join('\n') : '');
  process.exitCode = 1;
} finally {
  proceso.kill();
  servidor.kill();
  await dormir(1000);
  try { rmSync(perfil, { recursive: true, force: true }); } catch { /* el navegador puede tardar en soltarla */ }
}
