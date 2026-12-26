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
    const font = '"Inter Display","Inter","Noto Sans Display","Noto Sans",system-ui,sans-serif';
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
    const time = css(document.createElement('div'), { display: 'flex', 'align-items': 'baseline', 'letter-spacing': '-.035em' });
    const digits = document.createElement('span');
    const half = css(document.createElement('span'), { 'font-size': '.23em', 'letter-spacing': '.03em', 'margin-left': '.45em', opacity: '.8' });
    const date = css(document.createElement('div'), { font: '500 3vh/1.3 ' + font, 'margin-top': '1.6vh', 'padding-left': '.25em', opacity: '.9' });
    // Los datos van uno encima de otro y se turnan: así el ancho no cambia con cada uno
    const facts = css(document.createElement('div'), { display: 'grid', 'justify-items': 'start', font: '500 2.8vh/1.3 ' + font, 'margin-top': '1vh', 'padding-left': '.27em' });
    const turn = () => [...facts.children].forEach((el, i, all) =>
      css(el, { opacity: i === Math.floor(Date.now() / 8000) % all.length ? '.9' : '0' }));
    s.facts = list => {
      while (facts.children.length > list.length) facts.lastChild.remove();
      list.forEach(([name, value], i) => {
        let el = facts.children[i];
        if (!el) {
          el = css(document.createElement('div'), { 'grid-area': '1/1', opacity: '0', transition: 'opacity .8s' });
          el.append(css(document.createElement('span'), { opacity: '.85', 'margin-right': '.6em' }), document.createElement('span'));
          facts.append(el);
        }
        el.firstChild.textContent = name; el.lastChild.textContent = value;
      });
      turn();
    };
    time.append(digits, half); text.append(time, date, facts); inside.append(text, credit);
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
      date.textContent = day[0].toUpperCase() + day.slice(1);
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
    document.documentElement.append(box);
    try { box.showPopover(); } catch (e) {}
    // Con fotos la hora va más chica, para no taparlas
    s.style = photo => {
      if (!photo) s.light = null;
      css(time, { font: '500 ' + (photo ? '15vh' : '21vh') + '/1 ' + font });
      tick(true);
    };
    s.style(false); s.timer = setInterval(() => { tick(); turn(); }, 1000);
    box.animate([{ opacity: 0 }, { opacity: 1 }], 800);
  }
  if (s.box && o.show) {
    s.text.style.display = o.clock === false ? 'none' : 'block';
    if (o.facts) {
      const before = s.text.offsetHeight;
      s.facts(o.facts);
      if (s.text.offsetHeight !== before) s.tick(true);  // cambió de alto: que no se salga
    }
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
    }).catch(() => {});
  }
  const playing = [...document.querySelectorAll('video,audio')].some(v => !v.paused && !v.ended && v.readyState > 2);
  return { idle: (performance.now() - s.last) / 1000,
    touched: s.input === undefined ? null : (performance.now() - s.input) / 1000, playing, shown: !!s.box,
    visible: document.visibilityState === 'visible' };
}
