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
      s.bars(false);
    };
    // Chrome dibuja la barra de desplazamiento por encima de todo: se esconde mientras tanto
    s.bars = hidden => {
      try {
        if (!s.sheet) {
          s.sheet = new CSSStyleSheet();
          s.sheet.replaceSync('html, body { scrollbar-width: none !important } ' +
            'html::-webkit-scrollbar, body::-webkit-scrollbar { display: none !important }');
        }
        const others = [...document.adoptedStyleSheets].filter(x => x !== s.sheet);
        document.adoptedStyleSheets = hidden ? [...others, s.sheet] : others;
      } catch (e) {}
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
    const font = '"Inter Display","Inter","Noto Sans Display","Noto Sans",system-ui,sans-serif';
    const box = s.box = css(document.createElement('div'), { position: 'fixed', inset: '0', margin: '0',
      width: '100vw', height: '100vh', 'max-width': 'none', 'max-height': 'none', padding: '0', border: '0',
      background: '#000', display: 'block', cursor: 'none', 'z-index': '2147483647', overflow: 'hidden' });
    box.id = 'tv-casera-saver';
    box.setAttribute('popover', 'manual');
    // Aislado, para que los estilos de la página no muevan la foto ni la hora
    const inside = s.inside = box.attachShadow({ mode: 'open' });
    const text = s.text = css(document.createElement('div'), { position: 'absolute', color: '#b9bcc6', 'white-space': 'nowrap', 'z-index': '2' });
    const credit = s.credit = css(document.createElement('div'), { position: 'absolute', right: '3vh', bottom: '2vh', 'z-index': '2',
      color: '#fffc', font: '400 1.7vh/1.3 ' + font, 'text-shadow': '0 0 1vh #000, 0 0 .4vh #000' });
    const time = css(document.createElement('div'), { display: 'flex', 'align-items': 'baseline', 'letter-spacing': '-.035em' });
    const digits = document.createElement('span');
    const half = css(document.createElement('span'), { 'font-size': '.23em', 'letter-spacing': '.03em', 'margin-left': '.45em', opacity: '.8' });
    const date = css(document.createElement('div'), { font: '500 3vh/1.3 ' + font, 'margin-top': '1.6vh', 'padding-left': '.25em', opacity: '.9' });
    // Datos de la iMac: ocupan el lugar de la hora por turnos
    const panel = css(document.createElement('div'), { display: 'none', 'align-items': 'center', gap: '.2em', 'letter-spacing': '-.035em' });
    const crate = (x, y) => `M${x} ${y}h2.5v2.5h-2.5z`;
    const icons = {
      cpu: 'M7 5h10a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2zM9.5 9.5h5v5h-5zM9 5V2M15 5V2M9 22v-3M15 22v-3M5 9H2M5 15H2M22 9h-3M22 15h-3',
      ram: 'M3.5 6h17A1.5 1.5 0 0 1 22 7.5V16H2V7.5A1.5 1.5 0 0 1 3.5 6zM6.5 9.5v3M10.2 9.5v3M13.8 9.5v3M17.5 9.5v3M5 16v3M9.7 16v3M14.3 16v3M19 16v3',
      disk: 'M6.2 5h11.6a1.6 1.6 0 0 1 1.5 1.1L22 14v3.4a1.8 1.8 0 0 1-1.8 1.8H3.8A1.8 1.8 0 0 1 2 17.4V14l2.7-7.9A1.6 1.6 0 0 1 6.2 5zM2.2 13.6h19.6M6 16.5h.01M9 16.5h.01M12 16.5h.01',
      temp: 'M13.5 13.6V5a2.8 2.8 0 0 0-5.6 0v8.6a4.8 4.8 0 1 0 5.6 0zM10.7 9v8.4M17 4.5h3.2M17 8.5h3.2M17 12.5h3.2',
      down: 'M12 4v15.5M5 12.5l7 7 7-7', up: 'M12 20V4.5M5 11.5l7-7 7 7',
      docker: crate(3.6, 9.4) + crate(6.7, 9.4) + crate(9.8, 9.4) + crate(12.9, 9.4) + crate(6.7, 6.3) + crate(9.8, 6.3) + crate(9.8, 3.2)
        + 'M1.3 12.7h16.2c.5-1.7.2-3.2-.7-4.3l.9-.9c1.2.8 1.9 1.9 2 3.1 1.2-.3 2.3-.1 3.2.6-.7 1.7-2 2.5-3.8 2.5C17.6 18 14.3 20.8 9.3 20.8c-5 0-7.7-2.9-8-8.1z' };
    const icon = name => {
      const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
      svg.setAttribute('viewBox', '0 0 24 24'); path.setAttribute('d', icons[name]); svg.append(path);
      const solid = name === 'docker';
      css(path, { fill: solid ? 'currentColor' : 'none', stroke: solid ? 'none' : 'currentColor', 'stroke-width': '1.7', 'stroke-linecap': 'round', 'stroke-linejoin': 'round' });
      return css(svg, { width: '.8em', height: '.8em', flex: 'none', display: 'block' });
    };
    const paint = d => {
      const value = document.createElement('span'), unit = css(document.createElement('span'), { 'font-size': '.3em', 'letter-spacing': '0', 'margin-left': '.35em', opacity: '.8' });
      value.textContent = d.value; unit.textContent = d.unit;
      if (d.unit) value.append(unit);
      panel.replaceChildren(icon(d.icon), value);
    };
    let items = [], view = 0, turning = false;  // view: 0 = la hora; 1, 2… = un dato
    const start = performance.now(), TIME = 12, DATA = 7;  // segundos: hora, un dato, hora, el siguiente…
    const wanted = () => {
      const at = (performance.now() - start) / 1000, turn = Math.floor(at / (TIME + DATA));
      return !items.length || at % (TIME + DATA) < TIME ? 0 : 1 + turn % items.length;
    };
    const show = v => {
      view = v;
      css(time, { display: v ? 'none' : 'flex' }); css(panel, { display: v ? 'flex' : 'none' });
      if (v) paint(items[v - 1]);
      tick(true);
    };
    const turn = () => {
      const next = wanted();
      if (next === view || turning) return;
      turning = true;
      const out = text.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 400, fill: 'forwards' });
      out.onfinish = () => { turning = false; show(Math.min(next, items.length)); out.cancel(); text.animate([{ opacity: 0 }, { opacity: 1 }], 600); };
    };
    s.facts = list => {
      const changed = JSON.stringify(list) !== JSON.stringify(items);
      items = list;
      if (view > list.length) show(0);
      else if (view && changed) {
        paint(items[view - 1]);
        if (text.getBoundingClientRect().right > innerWidth * .98) tick(true);  // creció y ya no cabe ahí
      }
    };
    time.append(digits, half); text.append(time, panel, date); inside.append(text, credit);
    const zone = o.timezone ? { timeZone: o.timezone } : {};
    let minute = null;
    const tick = s.tick = force => {
      const now = new Date(), m = now.getMinutes();
      if (m === minute && !force) return;
      minute = m;
      const parts = new Intl.DateTimeFormat(o.lang, { ...zone, hour: 'numeric', minute: '2-digit', hour12: o.hour12 }).formatToParts(now);
      const get = type => parts.find(p => p.type === type)?.value || '';
      digits.textContent = get('hour') + ':' + get('minute');
      half.textContent = get('dayPeriod').replace(/[^\p{L}]/gu, '').toUpperCase();  // «p. m.» → «PM»
      half.style.display = half.textContent ? 'inline' : 'none';
      const day = now.toLocaleDateString(o.lang, { ...zone, weekday: 'long', day: 'numeric', month: 'long' });
      // Mientras se ven los datos, la hora pasa a la línea de abajo
      date.textContent = view ? items[view - 1].name + '  ·  ' + digits.textContent + (half.textContent && ' ' + half.textContent)
        : day[0].toUpperCase() + day.slice(1);
      // Cambia de lugar cada minuto para no dejar marca en la pantalla
      const w = text.offsetWidth, h = text.offsetHeight, edge = innerHeight * .06;
      const spots = Array.from({ length: s.light ? 60 : 1 }, () => {
        const x = edge + Math.random() * Math.max(0, innerWidth - w - edge * 2);
        const y = edge + Math.random() * Math.max(0, innerHeight - h - edge * 2);
        return { x, y, ...(s.light ? s.light(x, y, w, h) : { color: '#b9bcc6' }) };
      });
      // Sobre una foto, uno de los lugares donde mejor se lee, con letras blancas u oscuras
      if (s.light) spots.sort((a, b) => b.contrast - a.contrast);
      const spot = spots[Math.floor(Math.random() * Math.min(spots.length, 6))];
      css(text, { left: spot.x + 'px', top: spot.y + 'px', color: spot.color });
    };
    s.bars(true);
    document.documentElement.append(box);
    try { box.showPopover(); } catch (e) {}
    // Con fotos la hora va más chica, para no taparlas
    s.style = photo => {
      if (!photo) s.light = null;
      css(time, { font: '500 ' + (photo ? '15vh' : '21vh') + '/1 ' + font });
      css(panel, { font: '500 ' + (photo ? '15vh' : '21vh') + '/1 ' + font });
      tick(true);
    };
    s.style(false); s.timer = setInterval(() => { tick(); turn(); }, 1000);
    box.animate([{ opacity: 0 }, { opacity: 1 }], 800);
  }
  if (s.box && o.show) {
    s.text.style.display = o.clock === false ? 'none' : 'block';
    if (o.facts) s.facts(o.facts);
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
      // Mapa de luz de la foto, para saber dónde se lee la hora sin ponerle sombra
      const map = document.createElement('canvas'), mw = map.width = 96, mh = map.height = 54, m = map.getContext('2d');
      m.imageSmoothingQuality = 'high'; m.drawImage(c, 0, 0, mw, mh);
      const px = m.getImageData(0, 0, mw, mh).data, lin = v => (v /= 255) <= .04 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4;
      const lum = Float32Array.from({ length: mw * mh }, (_, i) => .2126 * lin(px[i * 4]) + .7152 * lin(px[i * 4 + 1]) + .0722 * lin(px[i * 4 + 2]));
      s.light = (x, y, w, h) => {
        const under = [];
        for (let j = Math.floor(y / H * mh); j < (y + h) / H * mh; j++)
          for (let i = Math.floor(x / W * mw); i < (x + w) / W * mw; i++) under.push(lum[Math.min(j, mh - 1) * mw + Math.min(i, mw - 1)]);
        under.sort((a, b) => a - b);
        const at = q => under[Math.floor((under.length - 1) * q)];
        const white = 1.05 / (at(.95) + .05), dark = (at(.05) + .05) / .056;
        return white >= Math.min(dark, 4.5) ? { contrast: white, color: '#fff' } : { contrast: dark, color: '#14161c' };
      };
      const old = s.photo;
      s.photo = c; s.inside.append(c);
      s.credit.textContent = o.photo.credit;
      s.style(true);
      s.text.animate([{ opacity: 0 }, { opacity: 1 }], 1200);
      c.animate([{ opacity: 0 }, { opacity: 1 }], 1200).onfinish = () => old?.remove();
    }).catch(e => { s.error = String(e); });
  }
  const playing = [...document.querySelectorAll('video,audio')].some(v => !v.paused && !v.ended && v.readyState > 2);
  return { idle: (performance.now() - s.last) / 1000,
    touched: s.input === undefined ? null : (performance.now() - s.input) / 1000, playing, shown: !!s.box, photo: !!s.photo,
    visible: document.visibilityState === 'visible' };
}
