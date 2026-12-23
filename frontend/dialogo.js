// ── CONFIRMACIONES (en lugar de las del navegador) ───────────────────────────
function confirmar(mensaje, { titulo = 'Confirmar', aceptar = 'Aceptar', peligro = true } = {}) {
  const d = document.createElement('dialog');
  d.className = 'dialogo';
  d.innerHTML = `<form method="dialog">
    <div class="dialogo-icono ${peligro ? 'peligro' : ''}">${icono(peligro ? 'papelera' : 'alerta')}</div>
    <h2></h2><p></p>
    <div class="dialogo-botones">
      <button value="no" class="btn-cancel" autofocus>Cancelar</button>
      <button value="si" class="btn-save"></button>
    </div>
  </form>`;
  d.querySelector('h2').textContent = titulo;
  d.querySelector('p').textContent = mensaje;
  d.querySelector('[value="si"]').textContent = aceptar;
  d.addEventListener('click', e => { if (e.target === d) d.close('no'); }); // clic fuera
  document.body.appendChild(d);
  d.showModal(); // Esc cancela y el foco queda dentro
  return new Promise(resolver => d.addEventListener('close', () => {
    d.remove();
    resolver(d.returnValue === 'si');
  }, { once: true }));
}
