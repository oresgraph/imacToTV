(o) => {
  // Protector de pantalla: negro con la hora, encima de cualquier página. El servidor llama
  // a esta función cada pocos segundos; devuelve si hay actividad o algo reproduciéndose.
  const css = (el, p) => { for (const k in p) el.style.setProperty(k, p[k]); return el; };
  let s = window.__tvSaver;
  if (!s) {
    s = window.__tvSaver = { last: performance.now(), box: null, swallow: 0 };
    s.hide = () => {
      if (!s.box) return;
      clearInterval(s.timer); s.box.remove(); s.box = null;
    };
    const input = e => {
      if (!e.isTrusted) return;
      if (e.type === 'mousemove') {  // Chrome repite este evento aunque el ratón esté quieto
        const pos = e.screenX + ',' + e.screenY, moved = s.pos !== undefined && s.pos !== pos;
        s.pos = pos;
        if (!moved) return;
      }
      s.last = performance.now();
      if (s.box) { s.hide(); s.swallow = s.last + 400; }
      // Lo que despierta la pantalla no debe además pulsar algo en la página
      if (e.type !== 'mousemove' && s.last < s.swallow) { e.preventDefault(); e.stopImmediatePropagation(); }
    };
    for (const type of ['keydown', 'mousemove', 'mousedown', 'mouseup', 'click', 'wheel', 'touchstart'])
      window.addEventListener(type, input, { capture: true, passive: false });
  }
  if (o.show === false) { s.hide(); s.last = performance.now(); }
  if (o.show === true && !s.box) {
    const font = '"Noto Sans Display","Noto Sans",system-ui,sans-serif';
    const box = s.box = css(document.createElement('div'), { position: 'fixed', inset: '0', margin: '0',
      width: '100vw', height: '100vh', 'max-width': 'none', 'max-height': 'none', padding: '0', border: '0',
      background: '#000', display: 'block', cursor: 'none', 'z-index': '2147483646', overflow: 'hidden' });
    box.id = 'tv-casera-saver';
    box.setAttribute('popover', 'manual');
    const text = css(document.createElement('div'), { position: 'absolute', color: '#b9bcc6', 'white-space': 'nowrap' });
    const time = css(document.createElement('div'), { font: '600 20vh/1 ' + font, 'font-variant-numeric': 'tabular-nums' });
    const date = css(document.createElement('div'), { font: '400 3vh/1.3 ' + font, color: '#7d818e', 'margin-top': '2vh' });
    text.append(time, date); box.append(text);
    const zone = o.timezone ? { timeZone: o.timezone } : {};
    let minute = null;
    const tick = () => {
      const now = new Date(), m = now.getMinutes();
      if (m === minute) return;
      minute = m;
      time.textContent = now.toLocaleTimeString(o.lang, { ...zone, hour: 'numeric', minute: '2-digit', hour12: o.hour12 });
      const day = now.toLocaleDateString(o.lang, { ...zone, weekday: 'long', day: 'numeric', month: 'long' });
      date.textContent = day[0].toUpperCase() + day.slice(1);
      // Cambia de lugar cada minuto para no dejar marca en la pantalla
      css(text, { left: Math.random() * Math.max(0, innerWidth - text.offsetWidth - innerHeight * .1) + innerHeight * .05 + 'px',
        top: Math.random() * Math.max(0, innerHeight - text.offsetHeight - innerHeight * .1) + innerHeight * .05 + 'px' });
    };
    document.documentElement.append(box);
    try { box.showPopover(); } catch (e) {}
    tick(); s.timer = setInterval(tick, 1000);
    box.animate([{ opacity: 0 }, { opacity: 1 }], 800);
  }
  const playing = [...document.querySelectorAll('video,audio')].some(v => !v.paused && !v.ended && v.readyState > 2);
  return { idle: (performance.now() - s.last) / 1000, playing, shown: !!s.box,
    visible: document.visibilityState === 'visible' };
}
