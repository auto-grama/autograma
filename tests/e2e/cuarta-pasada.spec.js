// Cuarta pasada de auditoría (2026-11-29, revisión a fondo con las skills de diseño).
const { test, expect } = require('@playwright/test');

test('«Desde … N versiones» no es más grande que los pesos del encabezado', async ({ page }) => {
  await page.goto('/index.html?todos');
  await page.waitForSelector('.th-precio .precio-desde');
  const r = await page.$eval('.th-precio .precio-desde', el => {
    const pesos = el.closest('.th-precio').querySelector('.precio-pesos');
    return { tag: el.tagName, desde: parseFloat(getComputedStyle(el).fontSize),
      pesos: pesos ? parseFloat(getComputedStyle(pesos).fontSize) : null, texto: el.textContent };
  });
  expect(r.tag).toBe('SMALL');
  if (r.pesos) expect(r.desde).toBeLessThanOrEqual(r.pesos + 0.5);
  expect(r.texto).not.toContain('·');
});

test('«Tamaño a escala» y «Fotos lado a lado» muestran que se abren', async ({ page, isMobile }) => {
  test.skip(isMobile, 'en el celular van dentro de «Ver las diferencias»');
  await page.goto('/index.html?autos=byd-song-pro,gwm-haval-h6-4wd');
  const s = page.locator('details.dif-mas summary').first();
  await expect(s).toBeVisible();
  const antes = await s.evaluate(el => ({ c: getComputedStyle(el, '::before').content, t: getComputedStyle(el, '::before').transform }));
  expect(antes.c).not.toBe('none');
  await s.click();
  const despues = await s.evaluate(el => getComputedStyle(el, '::before').transform);
  expect(despues).not.toBe(antes.t);
});

test('Ayudame a elegir explica las preguntas en una frase que se entiende', async ({ page }) => {
  await page.goto('/index.html');
  await expect(page.locator('#elegirHoja')).toContainText('Marcá lo que buscás en un auto y te sugerimos las mejores opciones. Podés saltear lo que no te importe.');
});
