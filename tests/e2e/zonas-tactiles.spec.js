// Tercera pasada de auditoría (2026-11-29): botones chicos de texto con 24 px de alto como mínimo (WCAG 2.5.8).
const { test, expect } = require('@playwright/test');

async function altos(page, sel) {
  return page.$$eval(sel, els => els.filter(e => e.offsetParent).map(e => Math.round(e.getBoundingClientRect().height)));
}

for (const [nombre, url, sel] of [
  ['Ayudame a elegir: mini-botones', '/index.html', '#elegirReiniciar'],
  ['Tabla: «Similares»', '/index.html?tabla', '.sim-btn'],
  ['Grupos: botones de cada auto', '/index.html?vista=grupos', '.grupo-auto'],
]) {
  test(`${nombre} miden 24 px de alto o más`, async ({ page }) => {
    await page.goto(url);
    await page.waitForSelector(sel);
    const h = await altos(page, sel);
    expect(h.length).toBeGreaterThan(0);
    for (const x of h) expect(x).toBeGreaterThanOrEqual(24);
  });
}

// Cuarta pasada (2026-11-29): el nombre de cada auto en el encabezado de la Tabla recibe el toque en 24 px de alto
// (con un ::before), sin cambiar el alto del encabezado ni el desplazamiento del encabezado compacto.
test('Tabla: el nombre del auto recibe toques en 24 px sin cambiar el encabezado', async ({ page }) => {
  await page.goto('/index.html?tabla');
  await page.waitForSelector('.th-nombre');
  const medir = () => page.evaluate(() => {
    const b = document.querySelector('.th-nombre');
    const bb = b.getBoundingClientRect();
    const zona = parseFloat(getComputedStyle(b, '::before').height);
    const cx = bb.left + bb.width / 2, cy = bb.top + bb.height / 2;
    const toca = y => { const e = document.elementFromPoint(cx, y); return !!e && b.contains(e); };
    return { alto: bb.height, zona, arriba: toca(cy - 11.5), abajo: toca(cy + 11.5),
      thead: document.getElementById('theadWrap').getBoundingClientRect().height,
      top: document.getElementById('theadWrap').style.top };
  });
  const r = await medir();
  expect(r.zona).toBeGreaterThanOrEqual(24);
  expect(r.arriba && r.abajo).toBe(true);
  // Sin el ::before el encabezado mide lo mismo: la zona no empuja nada.
  await page.addStyleTag({ content: '.th-nombre::before{display:none}' });
  const sin = await medir();
  expect(Math.abs(sin.thead - r.thead)).toBeLessThan(1);
  expect(sin.top).toBe(r.top);
});
