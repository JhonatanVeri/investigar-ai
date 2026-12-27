// ── VERIFICADOR DE REFERENCIAS ───────────────────────────────────────────────
const VER_ESTADOS = {
  encontrada:    ['Existe (comprueba los detalles en la fuente)', '#16a34a'],
  revisar:       ['Revisar', '#d97706'],
  no_encontrada: ['No encontrada', '#dc2626'],
  error:         ['Sin consultar', '#6b7280']
};

async function verificarReferencias() {
  const lineas = document.getElementById('ver-texto').value.split('\n').map(l => l.trim()).filter(Boolean);
  const referencias = lineas.filter(l => l.length > 15);
  const omitidas = lineas.length - referencias.length;
  if (omitidas) toast(`Se omitieron ${omitidas} líneas muy cortas: cada referencia va completa en una sola línea`);
  if (!referencias.length) return toast('Pega las referencias, una por línea');
  if (referencias.length > 30) return toast('Máximo 30 referencias por tanda');

  const btn = document.getElementById('btn-verificar');
  const salida = document.getElementById('ver-resultados');
  btn.disabled = true;
  salida.innerHTML = esqueleto(Math.min(referencias.length, 3), 'Consultando Crossref y arXiv...');
  try {
    const r = await fetch('/api/verify', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ referencias })
    });
    if (!r.ok) throw new Error(`El servidor respondió ${r.status}`);
    salida.innerHTML = (await r.json()).map(v => {
      const [etiqueta, color] = VER_ESTADOS[v.estado];
      const enlace = /^https:\/\//.test(v.url)
        ? `<div style="margin-top:6px"><a href="${escapeHtml(v.url)}" target="_blank" rel="noopener noreferrer" class="source-chip">${icono('enlace')} ${escapeHtml(v.titulo || v.url)}</a></div>` : '';
      return `<div class="citation-card">
        <div class="citation-label" style="color:${color}">${etiqueta}${v.detalle ? ' — ' + escapeHtml(v.detalle) : ''}</div>
        <div class="citation-format">${escapeHtml(v.referencia)}</div>${enlace}
      </div>`;
    }).join('');
  } catch (e) {
    salida.innerHTML = `<div class="sidebar-empty">${icono('alerta')} ${escapeHtml(e.message)}</div>`;
  }
  btn.disabled = false;
}
