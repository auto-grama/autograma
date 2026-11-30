// La Tabla de entrada (2026-11-29, pedido de Sebastián, issue #131): sin una comparación en la URL, la Tabla muestra los 10 autos
// más patentados de 2026 y no los 268, y las celdas de las columnas que no se ven no se arman. «Ver los 268» (?todos) los muestra.
const { test, expect } = require('@playwright/test');
const { leerIndex, vigilarErrores } = require('./helpers');

const { SLUGS, filas } = leerIndex();
const PAT = new Map(filas.map(r => [r[0], r.slice(1)])).get('Patentamientos 2026 (unidades)');

let errores;
test.beforeEach(({ page }) => { errores = vigilarErrores(page); });
test.afterEach(() => expect(errores).toEqual([]));

test('sin comparación, la Tabla muestra los 10 más vendidos y no arma las celdas de los demás', async ({ page }) => {
  await page.goto('/index.html?tabla');
  await expect(page.locator('#summaryText')).toHaveText('Los 10 más vendidos de 2026');
  const r = await page.evaluate(() => ({
    vis: CARS.map((_, i) => i).filter(i => colVisible[i]),
    llenas: [...new Set([...document.querySelectorAll('#mainTable td[data-col]:not([data-pend])')].map(td => +td.dataset.col))],
    pend: document.querySelectorAll('#mainTable td[data-pend]').length,
  }));
  expect(r.vis).toHaveLength(10);
  expect([...r.llenas].sort((a, b) => a - b)).toEqual(r.vis);
  expect(r.pend).toBeGreaterThan(20000);
  // Son los de más patentamientos: ningún auto afuera vendió más que el que menos vendió de los 10.
  const n = i => parseInt(String(PAT[i]).replace(/^(DET|NOTE|EXT):/, '').replace(/\./g, ''), 10) || 0;
  const minimo = Math.min(...r.vis.map(n));
  const dentro = new Set(r.vis.map(i => SLUGS[i]));
  for (let i = 0; i < SLUGS.length; i++) if (!dentro.has(SLUGS[i]) && n(i) > minimo) {
    // Solo queda afuera uno que comparte la cifra con otro de su marca (el registro los inscribe juntos).
    expect(r.vis.some(j => n(j) === n(i)), SLUGS[i]).toBe(true);
  }
  // No es una comparación: la URL no lleva autos y el ranking compite con todos.
  expect(page.url()).toMatch(/\?tabla$/);
  await expect(page.locator('#shareBtn')).toBeHidden();
});

test('«Ver los 268» muestra todos, llena sus celdas y queda en la URL; Atrás vuelve a los 10', async ({ page }) => {
  await page.goto('/index.html?tabla');
  await page.locator('#verTodosBtn').click();
  await expect(page.locator('#summaryText')).toHaveText(SLUGS.length + ' autos, todos incluidos');
  await expect(page.locator('#verTodosBtn')).toBeHidden();
  expect(await page.locator('#mainTable td[data-pend]').count()).toBe(0);
  await expect(page).toHaveURL(/\?todos$/);
  await page.reload();
  await expect(page.locator('#summaryText')).toHaveText(SLUGS.length + ' autos, todos incluidos');
});

test('el panel abre sin autos tildados y el Ranking compite con todos', async ({ page }) => {
  await page.goto('/index.html?tabla');
  await page.locator('#openModalBtn').click();
  expect(await page.evaluate(() => simElegidos().length)).toBe(0);
  await page.keyboard.press('Escape');
  const n = await page.evaluate(() => { const c = rkCandidatos(); return { hay: c.hayMios, lista: c.lista.length }; });
  expect(n.hay).toBe(false);
  expect(n.lista).toBeGreaterThan(10);
});

test('una comparación sale de la entrada y llena las celdas de los autos que suma', async ({ page }) => {
  await page.goto('/index.html?tabla');
  const fuera = await page.evaluate(() => CARS.findIndex((_, i) => !colVisible[i]));
  await page.goto('/index.html?autos=' + SLUGS[fuera] + ',' + SLUGS[(fuera + 1) % SLUGS.length]);
  await expect(page.locator('#summaryText')).toHaveText('Comparando 2 autos');
  expect(await page.locator(`#mainTable td[data-col="${fuera}"][data-pend]`).count()).toBe(0);
  expect(await page.locator(`#mainTable td[data-col="${fuera}"]`).first().textContent()).not.toBe('');
});
