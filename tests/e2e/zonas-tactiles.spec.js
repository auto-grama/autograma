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
