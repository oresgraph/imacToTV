(o) => {
  // Protector de pantalla: negro o fotos, con la hora, encima de cualquier página. El servidor llama
  // a esta función cada pocos segundos; devuelve si hay actividad o algo reproduciéndose.
  const css = (el, p) => { for (const k in p) el.style.setProperty(k, p[k]); return el; };
  let s = window.__tvSaver;
  if (!s) {
    s = window.__tvSaver = { last: performance.now(), box: null, swallow: 0 };
    s.hide = () => {
      if (!s.box) return;
      clearInterval(s.timer); s.box.remove(); s.box = s.photo = null;
    };
    const input = e => {
      if (!e.isTrusted) return;
      if (e.type === 'mousemove') {  // Chrome repite este evento aunque el ratón esté quieto
        const pos = e.screenX + ',' + e.screenY, moved = s.pos !== undefined && s.pos !== pos;
        s.pos = pos;
        if (!moved) return;
      }
      s.last = s.input = performance.now();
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
    // Aislado, para que los estilos de la página no muevan la foto ni la hora
    const inside = s.inside = box.attachShadow({ mode: 'open' });
    const text = s.text = css(document.createElement('div'), { position: 'absolute', color: '#b9bcc6', 'white-space': 'nowrap', 'z-index': '2' });
    const credit = s.credit = css(document.createElement('div'), { position: 'absolute', right: '3vh', bottom: '2vh', 'z-index': '2',
      color: '#fffc', font: '400 1.7vh/1.3 ' + font, 'text-shadow': '0 0 1vh #000, 0 0 .4vh #000' });
    const time = css(document.createElement('div'), { font: '600 20vh/1 ' + font, 'font-variant-numeric': 'tabular-nums' });
    const date = css(document.createElement('div'), { font: '400 3vh/1.3 ' + font, color: '#7d818e', 'margin-top': '2vh' });
    text.append(time, date); inside.append(text, credit);
    const zone = o.timezone ? { timeZone: o.timezone } : {};
    let minute = null;
    const tick = s.tick = force => {
      const now = new Date(), m = now.getMinutes();
      if (m === minute && !force) return;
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
    // Con fotos la hora va más chica y con sombra, para que se lea sobre cualquier imagen
    s.style = photo => {
      time.style.fontSize = photo ? '13vh' : '20vh';
      css(text, { color: photo ? '#fff' : '#b9bcc6', 'text-shadow': photo ? '0 0 3vh #000a, 0 .3vh 1vh #000a' : 'none' });
      date.style.color = photo ? '#fff' : '#7d818e';
      tick(true);
    };
    s.style(false); s.timer = setInterval(tick, 1000);
    box.animate([{ opacity: 0 }, { opacity: 1 }], 800);
  }
  if (s.box && o.show) {
    s.text.style.display = o.clock === false ? 'none' : 'block';
    if (o.photos === false && s.photo) { s.photo.remove(); s.photo = null; s.credit.textContent = ''; s.style(false); }
  }
  if (s.box && o.photo) {
    // La foto llega por dentro y se dibuja en un lienzo: así funciona también sobre
    // Netflix y otras páginas que no dejan cargar imágenes de afuera.
    const box = s.box, bytes = Uint8Array.from(atob(o.photo.data), c => c.charCodeAt(0));
    createImageBitmap(new Blob([bytes], { type: 'image/jpeg' })).then(img => {
      if (s.box !== box) return;
      const c = css(document.createElement('canvas'), { position: 'absolute', inset: '0', width: '100%', height: '100%' });
      c.width = innerWidth; c.height = innerHeight;
      const g = c.getContext('2d'), W = c.width, H = c.height;
      const put = (src, k, w = src.width, h = src.height) => g.drawImage(src, (W - w * k) / 2, (H - h * k) / 2, w * k, h * k);
      const cover = Math.max(W / img.width, H / img.height), fit = Math.min(W / img.width, H / img.height);
      if (img.width / img.height > 1.2) put(img, cover);
      else {  // vertical: entera, sobre la misma foto borrosa y oscura
        const tiny = document.createElement('canvas');
        tiny.width = 24; tiny.height = Math.round(24 * img.height / img.width);
        tiny.getContext('2d').drawImage(img, 0, 0, tiny.width, tiny.height);
        g.imageSmoothingQuality = 'high';
        put(tiny, Math.max(W / tiny.width, H / tiny.height));
        g.fillStyle = 'rgba(0,0,0,.55)'; g.fillRect(0, 0, W, H);
        put(img, fit);
      }
      img.close();
      const old = s.photo, first = !old;
      s.photo = c; s.inside.append(c);
      s.credit.textContent = o.photo.credit;
      if (first) s.style(true);
      c.animate([{ opacity: 0 }, { opacity: 1 }], 1200).onfinish = () => old?.remove();
    }).catch(() => {});
  }
  const playing = [...document.querySelectorAll('video,audio')].some(v => !v.paused && !v.ended && v.readyState > 2);
  return { idle: (performance.now() - s.last) / 1000,
    touched: s.input === undefined ? null : (performance.now() - s.input) / 1000, playing, shown: !!s.box,
    visible: document.visibilityState === 'visible' };
}
