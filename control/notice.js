(text, seconds) => {
  // Aviso abajo de la pantalla, encima de cualquier página. Sin texto, se quita.
  let box = document.getElementById('tv-casera-notice');
  if (box) { clearTimeout(box.hideTimer); box.remove(); }
  if (!text) return;
  box = document.createElement('div');
  box.id = 'tv-casera-notice';
  box.setAttribute('popover', 'manual');
  const css = { position: 'fixed', inset: 'auto 0 7vh 0', margin: '0 auto', width: 'fit-content',
    'max-width': '80vw', padding: '2.4vh 4vh', border: '0', 'border-radius': '3vh', 'text-align': 'center',
    background: 'rgba(16,18,26,.96)', color: '#fff', 'z-index': '2147483647', 'pointer-events': 'none',
    font: '600 3.2vh/1.35 "Noto Sans Display","Noto Sans",system-ui,sans-serif' };
  for (const k in css) box.style.setProperty(k, css[k]);
  box.textContent = text;
  document.documentElement.append(box);
  try { box.showPopover(); } catch (e) {}
  box.hideTimer = setTimeout(() => box.remove(), seconds * 1000);
}
