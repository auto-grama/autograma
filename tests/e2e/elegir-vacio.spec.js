// Ayudame a elegir arranca vacío (2026-11-21, auditoría de UX con Impeccable, decisión de Mati): antes arrancaba con 5 plazas,
// «Con niños», «Ciudad y ruta», «No sé» y el presupuesto más barato, y eso dejaba sugeridos enchufables sin que nadie los pidiera.
// Desde el issue #261 (2026-12-06, decisión de Sebastián) no se sugiere nada hasta que estén respondidas las tres preguntas que no
// tienen «Me da igual» (pasajeros, uso y carga): solo un cartel que dice cuáles faltan. Ya no se muestran «Los más vendidos».
const { test, expect } = require('@playwright/test');
const { vigilarErrores } = require('./helpers');

let errores;
test.beforeEach(async ({ page }) => { errores = vigilarErrores(page); await page.addInitScript(() => { try { localStorage.removeItem('elegir'); } catch (e) {} }); await page.goto('/index.html'); });
test.afterEach(() => expect(errores).toEqual([]));

const marcar = (page, k, v) => page.locator('label:has(input[name="el-' + k + '"][value="' + v + '"])').click();
const CARTEL = 'Para poder sugerirte autos tenés que marcar las opciones que no tienen selección: ';

test('al entrar no hay ninguna respuesta marcada y las cinco con «Me da igual» lo tienen tildado', async ({ page }) => {
  await expect(page.locator('input[name="el-plazas"]:checked, input[name="el-uso"]:checked, input[name="el-enchufe"]:checked')).toHaveCount(0);
  await expect(page.locator('input[name="el-quien"][value=""]')).toBeChecked();
  await expect(page.locator('#presuIgual')).toBeChecked();
  for (const k of ['prop', 'carro', 'seg']) await expect(page.locator('input[name="elm-' + k + '"][value="__igual"]')).toBeChecked();
  await expect(page.locator('input[name="elm-seg"]:not([value="__igual"]):checked')).toHaveCount(0);
  expect(await page.evaluate(() => [elegirResp.prop, elegirResp.seg])).toEqual(['', '']);
});

test('sin las tres respuestas clave no hay autos ni barra: solo el cartel con lo que falta', async ({ page }) => {
  await expect(page.locator('#elegirResTit')).toHaveText('Te sugerimos');
  await expect(page.locator('.elegir-faltan')).toHaveText(CARTEL + 'cuántos pasajeros, para qué lo vas a usar y si podés cargarlo.');
  await expect(page.locator('.elegir-res')).toHaveCount(0);
  await expect(page.locator('.elegir-barra')).toHaveCount(0);
  await expect(page.locator('.elegir-res-tit')).not.toHaveText(['Los más vendidos']);
  await marcar(page, 'uso', 'ciudad');
  await expect(page.locator('.elegir-faltan')).toHaveText(CARTEL + 'cuántos pasajeros y si podés cargarlo.');
  await marcar(page, 'plazas', '5');
  await expect(page.locator('.elegir-faltan')).toHaveText(CARTEL + 'si podés cargarlo.');
  await expect(page.locator('.elegir-res')).toHaveCount(0);
  await marcar(page, 'enchufe', 'si');
  await expect(page.locator('.elegir-faltan')).toHaveCount(0);
  await expect(page.locator('#elegirResTit')).toHaveText('Te sugerimos');
  await expect(page.locator('.elegir-res > li')).not.toHaveCount(0);
  await expect(page.locator('.elegir-barra')).toBeVisible();
  // La primera lista no dice «Antes, 0.»: antes no había ninguna.
  await expect(page.locator('.elegir-antes')).toHaveCount(0);
});

test('el enchufe sin responder no arma ninguna propulsión; respondido, sí', async ({ page }) => {
  await marcar(page, 'uso', 'mixto');
  expect(await page.evaluate(() => elegirResp.prop)).toBe('');
  await marcar(page, 'enchufe', 'no');
  expect(await page.evaluate(() => elegirResp.prop)).toBe('hev');
});

test('«Adulto atrás» sugiere mediano y grande, y los cuatro tamaños guardados de antes pasan a «Me da igual»', async ({ page }) => {
  await marcar(page, 'quien', 'adultos');
  await expect(page.locator('input[name="elm-seg"]:checked')).toHaveCount(2);
  expect(await page.evaluate(() => elegirResp.seg)).toBe('C,D');
  await page.evaluate(() => localStorage.setItem('elegir', JSON.stringify({ seg: 'A,B,C,D', segMan: true })));
  // Otra pestaña: la de este test borra lo guardado en cada carga (beforeEach).
  const otra = await page.context().newPage();
  await otra.goto('/index.html');
  expect(await otra.evaluate(() => elegirResp.seg)).toBe('');
  await expect(otra.locator('input[name="elm-seg"][value="__igual"]')).toBeChecked();
});
