// Barra de desplazamiento de los sitios: sin franja de fondo y semitransparente, flotando
// sobre la página. Se crea por código, sin innerHTML ni <style>: hay sitios que lo bloquean.
(() => {
  if (window.top !== window || window.__tvScroll) return;
  window.__tvScroll = true;
  const ID = 'tv-casera-scroll', COLOR = 'rgba(140,140,150,.55)';
  const css = new CSSStyleSheet();
  css.replaceSync('html, body { scrollbar-width:none !important } ' +
    'html::-webkit-scrollbar, body::-webkit-scrollbar { display:none !important }');
  document.adoptedStyleSheets = [...document.adoptedStyleSheets, css];

  let box, thumb, el, drag = null;
  function build() {
    document.getElementById(ID)?.remove();
    box = document.createElement('div'); thumb = document.createElement('div');
    box.id = ID; box.setAttribute('aria-hidden', 'true');
    const put = (node, rules) => { for (const [k, v] of Object.entries(rules)) node.style.setProperty(k, v, 'important'); };
    put(box, { all:'initial', position:'fixed', top:'0', right:'0', width:'16px', height:'0', 'z-index':'2147483646', display:'none', 'touch-action':'none' });
    put(thumb, { all:'initial', position:'absolute', top:'4px', bottom:'4px', right:'4px', width:'7px', 'border-radius':'4px',
      background:COLOR, 'box-shadow':'0 0 0 1px rgba(255,255,255,.16)' });
    box.append(thumb);
    box.addEventListener('pointerdown', e => { e.preventDefault(); e.stopPropagation(); box.setPointerCapture(e.pointerId); drag = { y:e.clientY, from:el.scrollTop }; });
    box.addEventListener('pointermove', e => { if (drag) el.scrollTo({ top:drag.from + (e.clientY - drag.y) * el.scrollHeight / innerHeight, behavior:'instant' }); });
    for (const end of ['pointerup', 'pointercancel']) box.addEventListener(end, () => { drag = null; });
    document.documentElement.append(box);
  }
  const over = node => getComputedStyle(node).overflowY;
  function scroller() {  // lo que se desplaza: la página entera o, en algunos sitios, el body
    const root = document.scrollingElement || document.documentElement, body = document.body;
    if (body && body !== root && /auto|scroll/.test(over(body)) && /auto|scroll|hidden/.test(over(document.documentElement)) && body.scrollHeight > body.clientHeight + 1) return body;
    const locked = over(document.documentElement) === 'hidden' || (over(document.documentElement) === 'visible' && body && over(body) === 'hidden');
    return !locked && root.scrollHeight > innerHeight + 1 ? root : null;
  }
  function paint() {
    el = scroller();
    if (!el) { box?.style.setProperty('display', 'none', 'important'); return; }
    if (!box?.isConnected) build();
    const size = Math.max(48, innerHeight * innerHeight / el.scrollHeight), room = el.scrollHeight - el.clientHeight;
    box.style.setProperty('height', size + 'px', 'important');
    box.style.setProperty('transform', `translateY(${(innerHeight - size) * Math.min(1, el.scrollTop / room)}px)`, 'important');
    box.style.setProperty('display', 'block', 'important');
  }
  // Los paneles con barra propia la conservan, sin fondo. Los que la esconden no se tocan
  function soften(node) {
    if (node?.nodeType === 1 && node !== document.documentElement && node !== document.body &&
        node.offsetWidth - node.clientWidth >= 10 && /auto|scroll/.test(over(node))) node.style.setProperty('scrollbar-color', COLOR + ' transparent');
  }
  let frame = 0;
  const soon = () => { frame ||= requestAnimationFrame(() => { frame = 0; paint(); }); };
  function start() {
    addEventListener('scroll', e => { soften(e.target); soon(); }, { capture:true, passive:true });
    addEventListener('resize', soon);
    const check = () => {
      if (document.hidden) return;
      for (let n = document.elementFromPoint(innerWidth / 2, innerHeight / 2); n; n = n.parentElement) soften(n);
      paint();
    };
    check(); setInterval(check, 1000);  // la página crece mientras carga
  }
  // Espera a que el sitio termine de armarse, para no estorbarle
  let started = false;
  const once = () => { if (!started && document.body) { started = true; start(); } };
  const later = () => setTimeout(once, 600);
  if (document.readyState === 'complete') later(); else addEventListener('load', later, { once:true });
  setTimeout(once, 4000);  // hay sitios que no terminan de cargar nunca
})();
