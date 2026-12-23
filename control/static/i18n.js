// Idiomas. El texto en español del código es la clave; control/locales/xx.json trae la
// traducción. Lo que falte en un idioma se ve en español.
const i18n = { lang:'es', dict:{}, missing:new Set(), sources:new WeakMap() };

function t(text, values = {}) {
  let out = i18n.dict[text];
  if (out === undefined) { if (i18n.lang !== 'es') i18n.missing.add(text); out = text; }
  for (const k in values) out = out.replace('{' + k + '}', values[k]);
  return out;
}

// Primer idioma preferido que esté disponible: ['pt-BR', 'en'] → 'pt'. Si no hay ninguno, inglés
const pickLang = (wanted, available) =>
  wanted.map(l => (l || '').slice(0, 2).toLowerCase()).find(l => available.includes(l))
  || (available.includes('en') ? 'en' : 'es');

async function setLang(lang) {
  if (lang === i18n.lang) return false;
  let dict = {};
  if (lang !== 'es') {
    const r = await fetch('/locales/' + lang + '.json');
    if (!r.ok) return false;
    dict = await r.json();
  }
  Object.assign(i18n, { lang, dict });
  document.documentElement.lang = lang;
  translatePage();
  return true;
}

// Traduce lo escrito en el HTML. Lo que cambia por código lleva data-dyn y usa t().
function translatePage() {
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT, {
    acceptNode: n => n.nodeType === 1 && (n.matches('script,style,[data-dyn]')) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT });
  for (let n = walk.nextNode(); n; n = walk.nextNode()) {
    if (n.nodeType === 3) {
      if (!i18n.sources.has(n)) i18n.sources.set(n, n.data);
      const src = i18n.sources.get(n), key = src.trim();
      if (/\p{L}/u.test(key)) n.data = src.replace(key, () => t(key));
    } else for (const attr of ['aria-label', 'placeholder']) {
      if (!n.hasAttribute(attr)) continue;
      const keep = 'src' + attr;
      n[keep] ??= n.getAttribute(attr);
      n.setAttribute(attr, t(n[keep]));
    }
  }
}
