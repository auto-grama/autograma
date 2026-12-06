// Quinta pasada de auditoría (2026-11-29): accesibilidad, crítica de diseño, ui-ux-pro-max y ux-copy.
const { test, expect } = require('@playwright/test');
const { leerIndex } = require('./helpers');
const fs = require('fs');
const path = require('path');

const RAIZ = path.resolve(__dirname, '../..');

// Zona que recibe el toque alrededor del centro de un elemento, medida con elementFromPoint.
const zona = (page, sel) => page.evaluate(s => {
  const b = document.querySelector(s); const bb = b.getBoundingClientRect();
  const cx = bb.left + bb.width / 2, cy = bb.top + bb.height / 2;
  const ok = (x, y) => { const e = document.elementFromPoint(x, y); return !!e && (e === b || b.contains(e)); };
  let l = 0, r = 0, u = 0, d = 0;
  while (ok(cx - l - 1, cy) && l < 60) l++; while (ok(cx + r + 1, cy) && r < 60) r++;
  while (ok(cx, cy - u - 1) && u < 60) u++; while (ok(cx, cy + d + 1) && d < 60) d++;
  return { w: l + r + 1, h: u + d + 1 };
}, sel);

test.describe('a 320 px', () => {
  test.use({ viewport: { width: 320, height: 700 } });

  test('la tabla de versiones de la ficha se desliza adentro de su caja y no desborda la ficha', async ({ page }) => {
    await page.goto('/index.html?auto=byd-song-pro');
    // Dos cajas desde la etapa 4: los precios de las versiones y «En qué se diferencian» (que llega con versiones.json).
    await expect(page.locator('#fichaVersDif .ficha-vers-caja, #fichaVersDif .ficha-vacio')).not.toHaveCount(0);
    const cajas = page.locator('#fichaHoja .ficha-vers-caja');
    await expect(cajas.first()).toHaveAttribute('aria-label', 'Versiones');
    for (const caja of await cajas.all()){
      await expect(caja).toHaveAttribute('role', 'region');
      await expect(caja).toHaveAttribute('tabindex', '0');
    }
    const r = await page.evaluate(() => { const h = document.getElementById('fichaHoja'); return { s: h.scrollWidth, c: h.clientWidth }; });
    expect(r.s).toBeLessThanOrEqual(r.c);
  });

  test('Ayudame a elegir no desborda la pantalla', async ({ page }) => {
    await page.goto('/index.html');
    await page.waitForSelector('#elegirHoja fieldset');
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
  });
});

test('los mangos del presupuesto reciben el toque en 44 × 44 px', async ({ page }) => {
  await page.goto('/index.html');
  await page.waitForSelector('#presuMin');
  for (const s of ['#presuMin', '#presuMax']) {
    const z = await zona(page, s);
    expect(z.w).toBeGreaterThanOrEqual(43);
    expect(z.h).toBeGreaterThanOrEqual(43);
  }
});

test('las flechitas de las fotos tienen una zona de 44 px de alto y ancho', async ({ page }) => {
  await page.goto('/index.html?todos');
  const z = await page.evaluate(() => {
    const b = document.querySelector('#theadTable .mini-nav.sig'); const cs = getComputedStyle(b, '::before');
    const bb = b.getBoundingClientRect();
    return { w: bb.width - parseFloat(cs.left) - parseFloat(cs.right), h: bb.height - parseFloat(cs.top) - parseFloat(cs.bottom) };
  });
  expect(z.w).toBeGreaterThanOrEqual(44);
  expect(z.h).toBeGreaterThanOrEqual(44);
});

test('las casillas miden 1,1 rem', async ({ page }) => {
  await page.goto('/index.html?todos');
  const w = await page.locator('#diffOnly').evaluate(e => e.getBoundingClientRect().width / parseFloat(getComputedStyle(document.documentElement).fontSize));
  expect(w).toBeGreaterThanOrEqual(1.09);
});

test('Concesionarios: los links miden 24 px de alto y los dos desplegables de provincia se distinguen', async ({ page }) => {
  await page.goto('/index.html?vista=concesionarios');
  await page.waitForSelector('.cc-linea');
  const chicos = await page.$$eval('#concesHoja a', as => as.filter(a => a.offsetParent).map(a => a.getBoundingClientRect().height).filter(h => h < 24));
  expect(chicos).toEqual([]);
  await expect(page.locator('label:has(#dondeProv) span')).toHaveText('Tu provincia');
  await expect(page.locator('label:has(#ccProv) span')).toHaveText('Provincia');
});

test('Concesionarios: el estado vacío dice qué probar', async ({ page }) => {
  await page.goto('/index.html?vista=concesionarios');
  await page.waitForSelector('#ccQ');
  await page.fill('#ccQ', 'zzzzzz no existe');
  await page.locator('#ccQ').dispatchEvent('input');
  await expect(page.locator('#concesHoja')).toContainText('Probá con otra provincia o con todas las marcas.');
});

test('la ficha: precio debajo del nombre, «Dónde comprarlo» lleno y los demás botones siguen', async ({ page }, info) => {
  await page.goto('/index.html?auto=byd-song-pro');
  const precio = page.locator('#fichaPrecio');
  await expect(precio).toContainText('USD');
  const pos = await page.evaluate(() => [document.getElementById('fichaNombre').getBoundingClientRect().bottom, document.getElementById('fichaPrecio').getBoundingClientRect().top, document.getElementById('fichaPrecio').getBoundingClientRect().bottom]);
  expect(pos[1]).toBeGreaterThanOrEqual(pos[0] - 1);
  if (info.project.name === 'celular') expect(pos[2]).toBeLessThan(844);   // en la primera pantalla
  await expect(page.locator('#fichaIrDonde')).toHaveClass(/primario/);
  await expect(page.locator('#fichaVerTabla')).toBeVisible();
  await expect(page.locator('#fichaSumar')).toBeVisible();
  // En la ficha, los links sueltos reciben el toque en 24 px.
  const chicos = await page.$$eval('#fichaHoja a, #fichaHoja .mini-btn', as => as.filter(a => a.offsetParent).map(a => a.getBoundingClientRect().height).filter(h => h < 24));
  expect(chicos).toEqual([]);
});

test('Ayudame a elegir: tocar una opción no abre su cartel; «Empezar de nuevo» aparece con respuestas', async ({ page }, info) => {
  // En la computadora el cartel se abre al pasar el puntero (y después de elegir el puntero sigue encima): se prueba al tocar.
  test.skip(info.project.name !== 'celular');
  await page.goto('/index.html');
  await expect(page.locator('#elegirReiniciar')).toBeHidden();
  const op = page.locator('.elegir-ops label:has(span[data-tip])').first();
  await op.click();
  await expect(page.locator('#tooltipBox')).not.toHaveClass(/visible/);
  await expect(page.locator('#elegirReiniciar')).toBeVisible();
});

test('Tabla: los autos sin video reservan el lugar del botón', async ({ page }) => {
  test.skip(page.viewportSize().width < 641, 'en el celular «Video» baja de renglón y el hueco no va');
  await page.goto('/index.html?todos');
  const altos = await page.$$eval('#theadTable .th-acciones', as => [...new Set(as.map(a => Math.round(a.getBoundingClientRect().height)))]);
  expect(altos.length).toBe(1);
  expect(await page.locator('.th-video-vacio').count()).toBeGreaterThan(0);
});

test('en el celular la ayuda del presupuesto va detrás de un «?»', async ({ page }, info) => {
  test.skip(info.project.name !== 'celular');
  await page.goto('/index.html');
  await expect(page.locator('.presu-ejes')).toBeHidden();
  await expect(page.locator('.presu-ayuda-btn')).toBeVisible();
});

test.describe('celular apaisado', () => {
  test.use({ viewport: { width: 844, height: 390 }, hasTouch: true, isMobile: true });
  test('el buscador va detrás de «Herramientas»', async ({ page }) => {
    await page.goto('/index.html?autos=byd-song-pro,byd-dolphin-mini');
    await expect(page.locator('#search')).toBeHidden();
    await page.locator('#herrBtn').click();
    await expect(page.locator('#search')).toBeVisible();
  });
});

test('textos de la quinta pasada', async () => {
  const { html } = leerIndex();
  const pag = fs.readFileSync(path.join(RAIZ, 'herramientas-paginas.py'), 'utf8');
  for (const t of ['Mover todo el rango de precio sin cambiar su ancho', 'Probá con otra provincia o con todas las marcas.',
    '<h3>Dónde flojea</h3>', 'placeholder="Buscar una característica…"', 'Todavía no hay una foto de esta versión: es la silueta de su carrocería.',
    'nolanzado:"Todavía no se lanzó en Argentina", discontinuado:"Ya no se vende"', '<h3>Similares para comparar</h3>']) expect(html).toContain(t);
  for (const t of ['«Mis autos»', '(referencia de Mati)', 'Dónde queda abajo', 'Buscar característica...', 'Parecidos para comparar',
    'Todavía no tenemos una foto', '<span class="seg-ejs"> · ']) expect(html).not.toContain(t);
  expect((html.match(/No se pudo cargar la red de concesionarios\.(?! Probá recargar la página\.)/g) || [])).toEqual([]);
  expect(pag).toContain("'nolanzado': 'Todavía no se lanzó en Argentina'");
  expect(pag).toContain("'discontinuado': 'Ya no se vende'");
  expect(pag).toContain('Todavía no hay una foto de esta versión');
  // Las flechas de fotos dicen lo mismo en todos lados.
  const flechas = [...html.matchAll(/aria-label="([^"]*)">(?:\\u2039|\\u203a|‹|›)</g)].map(m => m[1]).filter(t => /foto/i.test(t));
  expect(new Set(flechas)).toEqual(new Set(['Foto anterior', 'Foto siguiente']));
});

test('las páginas generadas usan Barlow Condensed en los títulos', async ({ page }) => {
  await page.goto('/autos/byd-song-pro.html');
  expect(await page.locator('h1').evaluate(e => getComputedStyle(e).fontFamily)).toContain('Barlow Condensed');
});
