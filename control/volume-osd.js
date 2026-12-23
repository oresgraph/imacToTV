(percent, muted) => {
  // Se crea sin innerHTML porque YouTube lo bloquea (Trusted Types).
  if (document.visibilityState !== 'visible') return;
  const SVG = 'http://www.w3.org/2000/svg';
  const css = (el, o) => { for (const k in o) el.style.setProperty(k, o[k]); return el; };
  let box = document.getElementById('tv-casera-volume');
  if (!box) {
    box = document.createElement('div');
    box.id = 'tv-casera-volume';
    box.setAttribute('popover', 'manual');  // queda encima del video a pantalla completa
    css(box, { position: 'fixed', inset: '5vh 0 auto 0', margin: '0 auto', width: '46vh',
      height: '8vh', padding: '0 3vh', border: '0', 'border-radius': '4vh', 'box-sizing': 'border-box',
      background: 'rgba(16,18,26,.94)', color: '#fff', 'align-items': 'center', gap: '2vh',
      'box-shadow': '0 1vh 4vh rgba(0,0,0,.5)', overflow: 'hidden', 'pointer-events': 'none',
      'z-index': '2147483647', transition: 'opacity .25s',
      font: '600 3vh "Noto Sans Display","Noto Sans",system-ui,sans-serif' });
    const svg = document.createElementNS(SVG, 'svg');
    svg.setAttribute('viewBox', '0 0 24 24');
    css(svg, { width: '3.6vh', height: '3.6vh', flex: 'none' });
    const path = document.createElementNS(SVG, 'path');
    for (const [k, v] of Object.entries({ fill: 'none', stroke: '#fff', 'stroke-width': '2',
      'stroke-linecap': 'round', 'stroke-linejoin': 'round' })) path.setAttribute(k, v);
    svg.append(path);
    const track = css(document.createElement('div'), { flex: '1', height: '.9vh',
      'border-radius': '1vh', background: 'rgba(255,255,255,.22)', overflow: 'hidden' });
    track.append(css(document.createElement('div'), { height: '100%', 'border-radius': '1vh',
      background: '#fff', transition: 'width .15s' }));
    const label = css(document.createElement('div'), { width: '10vh', 'text-align': 'right',
      'font-variant-numeric': 'tabular-nums', 'white-space': 'nowrap' });
    box.append(svg, track, label);
    document.documentElement.append(box);
  }
  const [svg, track, label] = box.children;
  svg.firstChild.setAttribute('d', 'M4 9.5v5h3.5L12 18.5v-13L7.5 9.5z' + (muted
    ? 'M16 9.5l5 5M21 9.5l-5 5'
    : 'M15.5 9a4.2 4.2 0 0 1 0 6' + (percent > 50 ? 'M18.3 6.5a8 8 0 0 1 0 11' : '')));
  track.firstChild.style.width = Math.min(percent, 100) + '%';
  track.style.opacity = muted ? '.4' : '1';
  label.textContent = percent + ' %';
  // Se vuelve a abrir para quedar por encima de lo último que entró a pantalla completa.
  try { if (box.matches(':popover-open')) box.hidePopover(); box.showPopover(); } catch (e) {}
  css(box, { display: 'flex', opacity: '1' });
  clearTimeout(box.hideTimer);
  box.hideTimer = setTimeout(() => {
    box.style.opacity = '0';
    box.hideTimer = setTimeout(() => { try { box.hidePopover(); } catch (e) {} box.style.display = 'none'; }, 300);
  }, 1800);
}
