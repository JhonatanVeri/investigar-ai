// ── ICONOS (trazo, heredan el color del texto) ───────────────────────────────
const TRAZOS = {
  copiar: '<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V5a1 1 0 0 1 1-1h10"/>',
  word: '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h6"/>',
  descargar: '<path d="M12 4v11M7 11l5 5 5-5M5 20h14"/>',
  papelera: '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5M14 11v5"/>',
  adjunto: '<path d="M20 11l-8 8a5 5 0 0 1-7-7l9-9a3.5 3.5 0 0 1 5 5l-9 9a2 2 0 0 1-3-3l8-8"/>',
  buscar: '<circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4.3-4.3"/>',
  enviar: '<path d="M12 19V5M6 11l6-6 6 6"/>',
  ejecutar: '<path d="M7 5l12 7-12 7z"/>',
  ia: '<path d="M12 3l2 6 6 2-6 2-2 6-2-6-6-2 6-2z"/><path d="M19 3v4M17 5h4"/>',
  web: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.500 2.700 3.800 5.700 3.800 9s-1.300 6.300-3.800 9c-2.500-2.700-3.800-5.700-3.800-9S9.500 5.700 12 3z"/>',
  enlace: '<path d="M10 14a4 4 0 0 0 6 .5l3-3a4 4 0 0 0-5.700-5.700l-1.500 1.500M14 10a4 4 0 0 0-6-.5l-3 3a4 4 0 0 0 5.700 5.700l1.500-1.500"/>',
  chat: '<path d="M21 12a8 8 0 0 1-8 8H4l2-3a8 8 0 1 1 15-5z"/>',
  robot: '<rect x="5" y="8" width="14" height="11" rx="3"/><path d="M12 4v4M9 13h.01M15 13h.01M9.500 16h5M2 13h3M19 13h3"/>',
  persona: '<circle cx="12" cy="8" r="4"/><path d="M4 21c1-4 4-6 8-6s7 2 8 6"/>',
  calendario: '<rect x="4" y="5" width="16" height="16" rx="2"/><path d="M4 10h16M9 3v4M15 3v4"/>',
  idea: '<path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.500 11c.5.5 1 1.200 1 2h5c0-.8.500-1.500 1-2A6 6 0 0 0 12 3z"/>',
  lapiz: '<path d="M4 20l1-4L16 5l3 3L8 19zM14 7l3 3"/>',
  grafica: '<path d="M4 20h16M7 20v-7M12 20V5M17 20v-10"/>',
  tarjetas: '<rect x="4" y="4" width="7" height="7" rx="1"/><rect x="13" y="4" width="7" height="7" rx="1"/><rect x="4" y="13" width="7" height="7" rx="1"/><rect x="13" y="13" width="7" height="7" rx="1"/>',
  tabla: '<path d="M4 6h16M4 12h16M4 18h16"/>',
  llave: '<circle cx="8" cy="15" r="4"/><path d="M11 12l8-8M16 7l3 3"/>',
  guardar: '<path d="M5 4h11l3 3v13H5zM8 4v5h7V4M8 20v-6h8v6"/>',
  cerrar: '<path d="M6 6l12 12M18 6L6 18"/>',
  check: '<path d="M5 12.500l4.500 4.500L19 7"/>',
  alerta: '<path d="M12 4l9 16H3zM12 10v4M12 17h.01"/>',
  repetir: '<path d="M20 11a8 8 0 1 0-2 6M20 5v6h-6"/>',
  reloj: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  salir: '<path d="M10 4H5v16h5M15 8l4 4-4 4M19 12H9"/>'
};

const icono = nombre => `<svg class="ico" viewBox="0 0 24 24" aria-hidden="true">${TRAZOS[nombre] || ''}</svg>`;

// <i data-i="nombre"></i> en el HTML se convierte en el icono
document.querySelectorAll('[data-i]').forEach(e => { e.outerHTML = icono(e.dataset.i); });
