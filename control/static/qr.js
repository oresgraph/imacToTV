// Código QR sin librerías: modo byte, corrección L, versiones 1 a 5 (hasta 106 letras).
function qrSvg(text) {
  const data = new TextEncoder().encode(text), DATA = [19,34,55,80,108], ECC = [7,10,15,20,26];
  const v = DATA.findIndex(n => data.length <= n - 2) + 1;
  if (!v) throw new Error('Texto demasiado largo para el QR');
  const n = 17 + 4 * v, total = DATA[v-1], ecLen = ECC[v-1];
  let bits = '0100' + data.length.toString(2).padStart(8, '0');
  data.forEach(b => bits += b.toString(2).padStart(8, '0'));
  bits += '0000';
  const words = bits.match(/.{8}/g).map(b => parseInt(b, 2));
  for (let p = 0xEC; words.length < total; p ^= 0xEC ^ 0x11) words.push(p);

  const mul = (a, b) => { let r = 0; for (let i = 7; i >= 0; i--) { r = (r << 1) ^ ((r >> 7) * 0x11D); r ^= ((b >> i) & 1) * a; } return r; };
  const gen = Array(ecLen).fill(0); gen[ecLen-1] = 1;
  for (let i = 0, root = 1; i < ecLen; i++, root = mul(root, 2))
    for (let j = 0; j < ecLen; j++) gen[j] = mul(gen[j], root) ^ (gen[j+1] || 0);
  const ec = Array(ecLen).fill(0);
  words.forEach(w => { const f = w ^ ec.shift(); ec.push(0); gen.forEach((g, i) => ec[i] ^= mul(g, f)); });
  const stream = [...words, ...ec];

  const m = Array.from({ length:n }, () => Array(n).fill(null));
  const set = (x, y, on) => { if (x >= 0 && y >= 0 && x < n && y < n) m[y][x] = !!on; };
  for (let i = 0; i < n; i++) { set(6, i, i % 2 === 0); set(i, 6, i % 2 === 0); }
  for (const [cx, cy] of [[3,3],[n-4,3],[3,n-4]])
    for (let y = -4; y <= 4; y++) for (let x = -4; x <= 4; x++) { const d = Math.max(Math.abs(x), Math.abs(y)); set(cx+x, cy+y, d !== 2 && d !== 4); }
  if (v > 1) for (let y = -2; y <= 2; y++) for (let x = -2; x <= 2; x++) set(n-7+x, n-7+y, Math.max(Math.abs(x), Math.abs(y)) !== 1);
  const fmt = 0b01000; let rem = fmt;
  for (let i = 0; i < 10; i++) rem = (rem << 1) ^ ((rem >> 9) * 0x537);
  const f = ((fmt << 10) | rem) ^ 0x5412, bit = i => (f >> i) & 1;
  for (let i = 0; i < 6; i++) set(8, i, bit(i));
  set(8, 7, bit(6)); set(8, 8, bit(7)); set(7, 8, bit(8));
  for (let i = 9; i < 15; i++) set(14 - i, 8, bit(i));
  for (let i = 0; i < 8; i++) set(n - 1 - i, 8, bit(i));
  for (let i = 8; i < 15; i++) set(8, n - 15 + i, bit(i));
  set(8, n - 8, 1);
  let k = 0;
  for (let right = n - 1; right >= 1; right -= 2) {
    if (right === 6) right = 5;
    for (let s = 0; s < n; s++) for (let j = 0; j < 2; j++) {
      const x = right - j, y = ((right + 1) & 2) === 0 ? n - 1 - s : s;
      if (m[y][x] === null) { m[y][x] = !!((stream[k >> 3] >> (7 - (k & 7))) & 1) !== ((x + y) % 2 === 0); k++; }
    }
  }
  let d = '';
  m.forEach((row, y) => row.forEach((on, x) => { if (on) d += `M${x+4} ${y+4}h1v1h-1z`; }));
  return `<svg viewBox="0 0 ${n+8} ${n+8}" shape-rendering="crispEdges"><path d="${d}"/></svg>`;
}
