// ── AYUDA: preguntas frecuentes y tutorial paso a paso ───────────────────────

// tab: pestaña que se abre; en: elemento que se ilumina
const PASOS = [
  { titulo: 'Bienvenido(a)', texto: 'En un recorrido corto te muestro para qué sirve cada parte. Puedes salir cuando quieras.', tab: 'inicio' },
  { titulo: 'Inicio', texto: 'Resumen de tu actividad y acceso a tus últimas conversaciones.', tab: 'inicio', en: '#nav-inicio' },
  { titulo: 'Chat', texto: 'Haz preguntas de investigación. Puedes elegir el área, adjuntar un PDF o activar la búsqueda web.', tab: 'chat', en: '#tab-chat .input-box' },
  { titulo: 'Proyectos', texto: 'Agrupa conversaciones, citas y archivos, con instrucciones que la IA sigue dentro del proyecto.', tab: 'proyectos', en: '#nav-proyectos' },
  { titulo: 'Proyecto activo', texto: 'Aquí eliges en qué proyecto trabajas.', tab: 'proyectos', en: '#sel-proyecto' },
  { titulo: 'Documentos', texto: 'Sube varios PDF, Word o TXT y pregunta. Cada dato indica de qué documento sale.', tab: 'documentos', en: '#tab-documentos .barra-documentos' },
  { titulo: 'Deep Search', texto: 'Busca en la web y resume con fuentes. Sin búsqueda web usa arXiv y Crossref, y lo avisa.', tab: 'deepsearch', en: '#tab-deepsearch .panel-search-row' },
  { titulo: 'Agente', texto: 'Planifica, busca en la web y en arXiv, redacta el informe y verifica sus referencias. Gasta tres consultas de tu límite diario.', tab: 'agente', en: '#tab-agente .input-box' },
  { titulo: 'ArXiv', texto: 'Busca artículos y guarda sus citas.', tab: 'arxiv', en: '#tab-arxiv .panel-search-row' },
  { titulo: 'Hipótesis y Redactar', texto: 'Formula hipótesis y redacta secciones académicas en APA o IEEE.', tab: 'hipotesis', en: '#nav-hipotesis, #nav-redactar' },
  { titulo: 'Verifica tus referencias', texto: 'La IA puede inventar citas. Pega tu bibliografía y compruébala en Crossref y arXiv antes de usarla.', tab: 'citas', en: '#ver-texto' },
  { titulo: 'Detector IA', texto: 'Estimación orientativa de texto generado y reescritura. No es el puntaje de Turnitin.', tab: 'detector', en: '#nav-detector' },
  { titulo: 'Usuarios', texto: 'Como administrador, aquí creas, desactivas y restableces cuentas, y nombras otros administradores.', tab: 'usuarios', en: '#nav-usuarios', soloAdmin: true },
  { titulo: 'Tu cuenta', texto: 'Desde tu nombre cambias la contraseña, pones claves de IA y cierras sesión.', tab: 'inicio', en: '.usuario-boton' },
  { titulo: 'Cuando tengas dudas', texto: 'Este botón abre las preguntas frecuentes, y desde ahí puedes repetir el tutorial.', tab: 'inicio', en: '#ayuda-boton' }
];

const PREGUNTAS = [
  ['¿Qué pasa con lo que escribo y subo?', 'Tus conversaciones y archivos se guardan en la base de datos de esta instalación. Para responder, el texto de tus preguntas y de los archivos usados se envía a Google (Gemini) o a Groq. Las búsquedas y la verificación de referencias consultan arXiv y Crossref, y las tipografías se cargan desde Google Fonts. No subas datos que no puedas compartir con ellos. El administrador no ve tus conversaciones desde la app, pero puede restablecer tu contraseña y tiene acceso al servidor y a las copias de seguridad.'],
  ['¿Puedo confiar en las citas que da la IA?', 'No sin comprobarlas: puede inventar referencias o cambiar autores. En Citas, usa "Verificar referencias" (Crossref y arXiv, máximo 30 por vez) y lee la fuente. Libros, tesis y páginas web pueden no aparecer aunque existan.'],
  ['¿Qué significa el porcentaje del Detector IA?', 'Es una estimación aproximada y sin validar, redondeada de 5 en 5. No es el puntaje de Turnitin, puede equivocarse con textos escritos por personas y no sirve como prueba contra nadie.'],
  ['¿Qué archivos puedo usar en Documentos?', 'PDF, Word y TXT. Cada respuesta indica su fuente y al pulsarla se ve el texto. Los PDF escaneados de hasta 30 páginas se transcriben con Gemini.'],
  ['¿Para qué sirven los proyectos?', 'Reúnen conversaciones, citas y archivos. Sus instrucciones se usan en Chat, Agente, Deep Search, Hipótesis, Redactar y Documentos.'],
  ['¿Cómo descargo mi trabajo?', 'Usa el botón Word en Chat, Agente, Hipótesis, Redactar, Documentos o Citas.'],
  ['¿Qué significa Gemini o Groq arriba a la derecha?', 'Es el proveedor de IA activo y puedes alternarlo. Si Gemini falla o tarda demasiado, responde Groq. Un PDF adjunto se usa en esa conversación hasta que lo quites con la ×. Los PDF adjuntos, Deep Search, el Agente y Web Search necesitan Gemini: si no está disponible verás un error en lugar de una respuesta.'],
  ['¿Hay un límite de consultas?', 'Sí, cada usuario tiene un límite diario (200 si no se ha cambiado). El administrador no tiene límite.'],
  ['¿Cómo cambio mi contraseña o qué hago si la olvidé?', 'Pulsa tu nombre y elige Contraseña. Si la olvidaste, pide al administrador que la restablezca (al ingresar tendrás que cambiar la que te den); si quien la olvidó es el administrador, se recupera en el servidor con scripts/crear_usuario.py. Debe tener al menos 10 caracteres.'],
  ['¿Cómo creo o desactivo una cuenta?', 'En la sección Usuarios. Allí también se da o se quita el rol de administrador. Al eliminar una cuenta se borran todos sus datos. No muestra conversaciones, pero al restablecer una contraseña se puede entrar en esa cuenta: hazlo solo si la persona lo pide.', 'admin']
];

let esAdmin = false;
let claveTutorial = '';

const sinTildes = t => t.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

function iniciarAyuda(usuario, admin) {
  esAdmin = admin;
  claveTutorial = 'tutorialVisto:' + usuario;

  const caja = document.createElement('div');
  caja.innerHTML = `
    <section id="ayuda-panel" role="dialog" aria-label="Preguntas frecuentes" hidden>
      <header><h2>Preguntas frecuentes</h2><button type="button" class="ayuda-cerrar" aria-label="Cerrar">${icono('cerrar')}</button></header>
      <input type="search" class="modal-input" placeholder="Buscar..." aria-label="Buscar en las preguntas">
      <div class="ayuda-lista"></div>
      <p class="ayuda-nada" hidden>No encontramos esa pregunta. Prueba con otra palabra.</p>
      <button type="button" class="btn-search ayuda-tutorial">Ver el tutorial</button>
    </section>
    <button type="button" id="ayuda-boton" title="Preguntas frecuentes" aria-label="Preguntas frecuentes" aria-expanded="false">?</button>`;
  document.body.append(...caja.children);

  const panel = document.getElementById('ayuda-panel');
  const boton = document.getElementById('ayuda-boton');
  const lista = panel.querySelector('.ayuda-lista');
  for (const [pregunta, respuesta, rol] of PREGUNTAS) {
    if (rol === 'admin' && !admin) continue;
    const d = document.createElement('details');
    d.name = 'faq';
    d.innerHTML = '<summary></summary><p></p>';
    d.querySelector('summary').textContent = pregunta;
    d.querySelector('p').textContent = respuesta;
    lista.appendChild(d);
  }

  const mostrar = si => { panel.hidden = !si; boton.setAttribute('aria-expanded', si); };
  boton.onclick = () => mostrar(panel.hidden);
  panel.querySelector('.ayuda-cerrar').onclick = () => mostrar(false);
  panel.querySelector('.ayuda-tutorial').onclick = () => { mostrar(false); verTutorial(); };
  panel.querySelector('input').oninput = e => {
    const q = sinTildes(e.target.value.trim());
    let visibles = 0;
    for (const d of lista.children) {
      d.hidden = !sinTildes(d.textContent).includes(q);
      if (!d.hidden) visibles++;
    }
    panel.querySelector('.ayuda-nada').hidden = visibles > 0;
  };
  document.addEventListener('mousedown', e => { if (!panel.contains(e.target) && e.target !== boton) mostrar(false); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape') mostrar(false); });

  let visto = true;
  try { visto = !!localStorage.getItem(claveTutorial); } catch {}
  if (!visto) setTimeout(() => { if (!document.querySelector('dialog[open], .overlay.open')) verTutorial(); }, 700);
}

function verTutorial() {
  if (document.getElementById('tutorial')) return;
  const pasos = PASOS.filter(p => !p.soloAdmin || esAdmin);
  const volverA = currentTab;
  let i = 0;

  const d = document.createElement('dialog');
  d.id = 'tutorial';
  d.innerHTML = `<div class="tutorial-foco"></div>
    <div class="tutorial-tarjeta" aria-live="polite">
      <small></small><h2></h2><p></p>
      <div class="tutorial-botones">
        <button type="button" class="tutorial-salir">Salir</button>
        <span></span>
        <button type="button" class="btn-cancel tutorial-atras">Atrás</button>
        <button type="button" class="btn-save tutorial-seguir"></button>
      </div>
    </div>`;
  const foco = d.querySelector('.tutorial-foco');
  const tarjeta = d.querySelector('.tutorial-tarjeta');

  // Unión de los elementos señalados que estén visibles
  const zona = selector => {
    const rs = [...document.querySelectorAll(selector || null)].map(e => e.getBoundingClientRect()).filter(r => r.width && r.height);
    if (!rs.length) return null;
    const x = Math.min(...rs.map(r => r.left)), y = Math.min(...rs.map(r => r.top));
    return { x, y, ancho: Math.max(...rs.map(r => r.right)) - x, alto: Math.max(...rs.map(r => r.bottom)) - y };
  };

  const colocar = () => {
    const z = pasos[i].en ? zona(pasos[i].en) : null;
    const m = 6, W = window.innerWidth, H = window.innerHeight;
    Object.assign(foco.style, z
      ? { left: z.x - m + 'px', top: z.y - m + 'px', width: z.ancho + 2 * m + 'px', height: z.alto + 2 * m + 'px' }
      : { left: W / 2 + 'px', top: H / 2 + 'px', width: '0px', height: '0px' });
    const tw = tarjeta.offsetWidth, th = tarjeta.offsetHeight;
    let x = (W - tw) / 2, y = (H - th) / 2;
    if (z) {
      if (z.x + z.ancho + tw + 24 < W && z.x < W / 3) { x = z.x + z.ancho + 18; y = z.y; }
      else {
        x = z.x + z.ancho / 2 - tw / 2;
        y = z.y + z.alto + th + 24 < H ? z.y + z.alto + 18 : z.y - th - 18;
      }
    }
    tarjeta.style.left = Math.max(10, Math.min(x, W - tw - 10)) + 'px';
    tarjeta.style.top = Math.max(10, Math.min(y, H - th - 10)) + 'px';
  };

  let espera;
  const mostrarPaso = () => {
    const p = pasos[i];
    if (p.tab && p.tab !== currentTab) switchTab(p.tab);
    // en el celular el menú está escondido: se abre si el paso señala algo de él
    document.body.classList.toggle('menu-abierto', esCelular() && !!p.en?.startsWith('#nav-'));
    d.querySelector('small').textContent = `Paso ${i + 1} de ${pasos.length}`;
    d.querySelector('h2').textContent = p.titulo;
    d.querySelector('p').textContent = p.texto;
    d.querySelector('.tutorial-atras').hidden = i === 0;
    d.querySelector('.tutorial-seguir').textContent = i === pasos.length - 1 ? 'Terminar' : 'Siguiente';
    colocar();
    clearTimeout(espera);
    espera = setTimeout(colocar, 260); // cuando terminan de moverse el menú y el panel
  };

  d.querySelector('.tutorial-salir').onclick = () => d.close();
  d.querySelector('.tutorial-atras').onclick = () => { i--; mostrarPaso(); };
  d.querySelector('.tutorial-seguir').onclick = () => {
    if (i === pasos.length - 1) return d.close();
    i++;
    mostrarPaso();
  };
  window.addEventListener('resize', colocar);
  d.addEventListener('close', () => {
    clearTimeout(espera);
    window.removeEventListener('resize', colocar);
    d.remove();
    document.body.classList.remove('menu-abierto');
    try { localStorage.setItem(claveTutorial, '1'); } catch {}
    switchTab(volverA);
  });
  document.body.appendChild(d);
  d.showModal(); // Esc sale y el foco queda dentro
  d.querySelector('.tutorial-seguir').focus();
  mostrarPaso();
}
