// Logos de marcas y grupos (2026-10-05): logos/ + logos-fuentes.tsv, como las fotos.
// Lo que más importa: que cada logo tenga su respaldo en Commons con licencia libre, que
// ningún SVG traiga scripts ni recursos externos, y que no quede ninguno roto en pantalla.
const fs = require('fs');
const path = require('path');
const { test, expect } = require('@playwright/test');
const { leerIndex, vigilarErrores, FILAS_DATOS, N_FILAS, abrirGeneral } = require('./helpers');

const RAIZ = process.env.AUTOLOFY_RAIZ || path.resolve(__dirname, '../..');
const { html } = leerIndex();
const LOGOS = JSON.parse(/const LOGOS = (\{.*?\});\n/.exec(html)[1]);
const LOGO_MARCA = JSON.parse(/const LOGO_MARCA = (\{.*?\});\n/.exec(html)[1]);
const LOGO_GRUPO = JSON.parse(/const LOGO_GRUPO = (\{.*?\});\n/.exec(html)[1]);
const tsv = fs.readFileSync(path.join(RAIZ, 'logos-fuentes.tsv'), 'utf8').trim().split('\n');
const cab = tsv[0].split('\t');
const FUENTES = tsv.slice(1).map(l => Object.fromEntries(l.split('\t').map((v, i) => [cab[i], v])));

test.describe('logos/ y logos-fuentes.tsv', () => {
  test('cada logo existe y está anotado: de Commons con licencia libre, o el oficial de la marca', () => {
    const archivos = fs.readdirSync(path.join(RAIZ, 'logos')).map(f => 'logos/' + f).sort();
    // Cada logo tiene su versión para fondo claro (f) y, si la marca la publica, la de fondo oscuro (fo); Rely y BAIC usan el mismo archivo en los dos.
    expect([...new Set(Object.values(LOGOS).flatMap(l => [l.f, l.fo]).filter(Boolean))].sort()).toEqual(archivos);
    expect(FUENTES.map(f => f.archivo).sort()).toEqual(archivos);
    for (const f of FUENTES) {
      expect(['commons', 'oficial'], f.archivo).toContain(f.origen);
      expect(f.pagina, f.archivo).toMatch(/^https:\/\//);
      if (f.origen === 'commons') {
        // Desde el 2026-11-02 (pedido de Mati) también valen los logos oficiales de la marca, sin modificar; los de Commons siguen con licencia libre.
        expect(f.licencia, f.archivo).toMatch(/^(Dominio público|CC0|CC BY)/);
        expect(f.pagina, f.archivo).toMatch(/^https:\/\/commons\.wikimedia\.org\//);
        expect(f.archivo_commons, f.archivo).toMatch(/^File:/);
      } else {
        expect(f.licencia, f.archivo).toBe('Logo oficial de la marca');
      }
    }
  });

  test('ningún SVG trae scripts ni recursos externos', () => {
    for (const f of new Set(Object.values(LOGOS).flatMap(l => [l.f, l.fo]).filter(Boolean))) {
      if (!f.endsWith('.svg')) continue;
      const t = fs.readFileSync(path.join(RAIZ, f), 'utf8');
      expect(t, f).not.toMatch(/<script|foreignObject|<image|\son[a-z]+=|href="(?!#)/i);
      expect(/<svg[^>]*>/.exec(t)[0], f + ': sin viewBox no escala dentro de <img>').toContain('viewBox');
    }
  });

  // 2026-12-10, pedido de Mati (skill logos-e-isologos): cada archivo va recortado al dibujo, sin margen propio.
  test('ningún logo trae margen vacío alrededor del dibujo', () => {
    const { execFileSync } = require('child_process');
    execFileSync('node', [path.join(RAIZ, 'herramientas-logos.js'), '--check'], { cwd: RAIZ, stdio: 'pipe' });
  });

  test('las marcas y grupos apuntan a logos que existen', () => {
    for (const k of [...Object.values(LOGO_MARCA), ...Object.values(LOGO_GRUPO)]) expect(LOGOS[k], k).toBeTruthy();
  });
});

let errores;
test.beforeEach(async ({ page }) => { errores = vigilarErrores(page); });
test.afterEach(() => expect(errores).toEqual([]));

const rotos = page => page.evaluate(async () => {
  const imgs = [...document.querySelectorAll('.logo img')];
  imgs.forEach(i => { i.loading = 'eager'; });
  await Promise.all(imgs.map(i => i.decode().catch(() => {})));
  return { total: imgs.length, rotos: imgs.filter(i => !i.naturalWidth).map(i => i.getAttribute('src')) };
});

test('la vista Grupos y el filtro de Marca muestran los logos, ninguno roto', async ({ page }) => {
  await page.goto('/index.html?todos');
  await expect(page.locator(FILAS_DATOS)).toHaveCount(N_FILAS);
  const marcas = await rotos(page);
  expect(marcas.rotos).toEqual([]);
  expect(marcas.total).toBeGreaterThan(10);
  await abrirGeneral(page); await page.locator('#gruposBtn').click();
  await expect(page.locator('#gruposHoja .grupo-cabeza .logo')).toHaveCount(Object.keys(LOGO_GRUPO).length);
  expect((await rotos(page)).rotos).toEqual([]);
});

// Cada tema muestra la versión de la marca para su fondo, sin placa blanca cuando la marca publica la versión para fondo
// oscuro (2026-12-10, pedido de Mati). Las que no la publican siguen sobre la placa en el oscuro.
for (const tema of ['light', 'dark']) test('la lista de marcas usa la versión del logo para el fondo del tema ' + tema, async ({ page }) => {
  await page.emulateMedia({ colorScheme: tema });
  await page.goto('/index.html?todos');
  await page.click('#openModalBtn');
  await page.click('#brandDropdownBtn');
  const vistos = await page.locator('#brandList .logo').evaluateAll(ls => ls.map(l => {
    const v = [...l.querySelectorAll('img')].find(i => getComputedStyle(i).display !== 'none');
    return { src: v && v.getAttribute('src'), dos: l.classList.contains('dos'), osc: l.classList.contains('osc'), fondo: getComputedStyle(l).backgroundColor };
  }));
  expect(vistos.length).toBeGreaterThan(40);
  for (const v of vistos){
    const l = Object.values(LOGOS).find(x => x.f === v.src || x.fo === v.src);
    expect(l, v.src).toBeTruthy();
    if (tema === 'dark' && v.dos) expect(v.src).toBe(l.fo);
    if (tema === 'light') expect(v.src).toBe(l.f);
    const sinPlaca = tema === 'light' ? !v.osc : v.dos;
    if (sinPlaca) expect(v.fondo, v.src).toBe('rgba(0, 0, 0, 0)');
    else expect(v.fondo, v.src).not.toBe('rgba(0, 0, 0, 0)');
  }
});

test('la proporción anotada de cada logo coincide con el archivo', async ({ page }) => {
  await page.goto('/index.html?todos');
  const malas = await page.evaluate(async logos => {
    const out = [];
    for (const l of Object.values(logos)) for (const [f, r] of [[l.f, l.r], [l.fo, l.ro]]) {
      if (!f) continue;
      const i = new Image(); i.src = f; await i.decode().catch(() => {});
      const real = i.naturalWidth / i.naturalHeight;
      if (!(Math.abs(real - r) / real < 0.03)) out.push(f + ' anotada ' + r + ', real ' + real.toFixed(3));
    }
    return out;
  }, LOGOS);
  expect(malas).toEqual([]);
});
