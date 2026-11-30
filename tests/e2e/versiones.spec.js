// Versiones de cada modelo (issue #224, docs/versiones-por-modelo.md). VERSIONES_PRECIO (en index.html), versiones.json
// y versiones-fuentes.tsv los escribe herramientas-versiones.py; este test falla si alguien los toca a mano y quedan
// desparejos, o si una versión hereda en silencio una fila de versión de su modelo.
const { test, expect } = require('@playwright/test');
const fs = require('fs');
const path = require('path');
const { leerIndex } = require('./helpers');

const RAIZ = path.join(__dirname, '..', '..');
const { html, SLUGS, filas } = leerIndex();
const FILAS = new Map(filas.map(r => [r[0], r.slice(1)]));
const PRECIO_DATA = FILAS.get('Precio de lista (versión más completa de la tabla)');
const m = /\/\*versiones:inicio\*\/const VERSIONES_PRECIO = (.*?);\/\*versiones:fin\*\//s.exec(html);
const PRECIOS = m ? JSON.parse(m[1]) : {};
const rutaJson = path.join(RAIZ, 'versiones.json');
const JS = fs.existsSync(rutaJson) ? JSON.parse(fs.readFileSync(rutaJson, 'utf8')) : { filas: [], versiones: {} };
const rutaTsv = path.join(RAIZ, 'versiones-fuentes.tsv');
const FUENTES = fs.existsSync(rutaTsv)
  ? fs.readFileSync(rutaTsv, 'utf8').split('\n').filter(l => l && !l.startsWith('#')).map(l => l.split('\t'))
  : [];
const visible = c => c.replace(/^(DET|NOTE|EXT|NR):/, '').split('|')[0];

test('los tres archivos de versiones existen juntos o no existe ninguno', () => {
  const hay = [!!m, fs.existsSync(rutaJson), fs.existsSync(rutaTsv)];
  expect(hay.every(Boolean) || hay.every(x => !x), JSON.stringify(hay)).toBe(true);
});

test('cada modelo tiene una sola versión de referencia, la de la tabla, con el precio de DATA', () => {
  for (const [modelo, lista] of Object.entries(PRECIOS)) {
    const k = SLUGS.indexOf(modelo);
    expect(k, modelo).toBeGreaterThanOrEqual(0);
    const refs = lista.filter(x => x.ref);
    expect(refs.length, modelo).toBe(1);
    expect(refs[0].v, modelo).toBe(modelo);
    expect(refs[0].p, modelo).toBe(PRECIO_DATA[k]);
    expect(lista.length, `${modelo}: un modelo con versiones tiene más de una`).toBeGreaterThan(1);
  }
});

test('los slugs de versión son únicos, arrancan con la marca y no chocan con otro auto', () => {
  const vistos = new Set();
  for (const [modelo, lista] of Object.entries(PRECIOS)) {
    for (const x of lista) {
      expect(vistos.has(x.v), `repetida ${x.v}`).toBe(false);
      vistos.add(x.v);
      expect(x.n, x.v).not.toBe('');
      if (x.ref) continue;
      expect(x.v).toMatch(/^[a-z0-9]+(-[a-z0-9]+)*$/);
      expect(x.v.startsWith(modelo.split('-')[0] + '-'), x.v).toBe(true);
      expect(SLUGS.includes(x.v), `${x.v} es otro auto de la tabla`).toBe(false);
      // Etapa 2: una versión con solo el precio lleva pend y no tiene filas (nunca hereda las de la columna).
      if (x.pend) { expect(x.pend, x.v).toBe(1); expect(JS.versiones[x.v], `${x.v} pend con filas`).toBeFalsy(); continue; }
      expect(JS.versiones[x.v], `${x.v} no está en versiones.json`).toBeTruthy();
      expect(JS.versiones[x.v].modelo).toBe(modelo);
      expect(JS.versiones[x.v].nombre).toBe(x.n);
    }
  }
  expect(Object.keys(JS.versiones).every(v => vistos.has(v)), 'versión de versiones.json sin precio').toBe(true);
});

test('ninguna versión hereda una fila de versión: las trae todas, con las reglas de las celdas de DATA', () => {
  for (const f of JS.filas) expect(FILAS.has(f), f).toBe(true);
  for (const [v, { celdas }] of Object.entries(JS.versiones)) {
    expect(Object.keys(celdas).sort(), v).toEqual([...JS.filas].sort());
    for (const [f, c] of Object.entries(celdas)) {
      if (c === '=ref' || ['YES', 'NO', 'OPT', 'ND'].includes(c)) continue;
      if (c.includes('|')) expect(c, `${v} · ${f}`).toMatch(/^(NR|NOTE|EXT|DET):/);
      expect(visible(c), `${v} · ${f}`).not.toMatch(/^(YES|NO|OPT|ND)\b\s*\S/);
    }
  }
});

test('cada precio y cada celda de versión tiene su fuente https registrada', () => {
  const reg = new Map(FUENTES.map(f => [f[0] + '\t' + f[1], f]));
  const esperar = (v, fila, celda) => {
    const f = reg.get(v + '\t' + fila);
    expect(f, `sin fuente: ${v} · ${fila}`).toBeTruthy();
    expect(f[2], `${v} · ${fila}`).toBe(celda === '=ref' ? '=ref' : visible(celda));
    expect(f[5]).toMatch(/^https:\/\/\S+$/);
    expect(f[6]).toMatch(/^[0-9a-f]{64}$|^leída en línea, sin hash$/);
    expect(f[7]).toMatch(/^\d{4}-\d{2}-\d{2}$/);
  };
  for (const lista of Object.values(PRECIOS)) for (const x of lista) esperar(x.v, 'Precio de lista', x.p);
  for (const [v, { celdas }] of Object.entries(JS.versiones)) for (const [f, c] of Object.entries(celdas)) esperar(v, f, c);
});

// Etapa 2: debajo del precio de cada modelo con versiones va «Desde» con la más barata, y su ficha las lista todas.
test('el encabezado dice desde cuánto y cuántas versiones, y la ficha las lista de la más barata a la más cara', async ({ page }) => {
  const [modelo, lista] = Object.entries(PRECIOS).find(([, l]) => l.length > 2) || [];
  test.skip(!modelo, 'no hay versiones cargadas');
  await page.goto('/index.html?tabla');
  const desde = page.locator('th[data-idx="' + SLUGS.indexOf(modelo) + '"] .precio-desde');
  await expect(desde).toContainText(lista.length + ' versiones');
  await page.goto('/index.html?auto=' + modelo);
  const filasFicha = page.locator('.ficha-versiones > .ficha-vers-caja tbody tr');
  await expect(filasFicha).toHaveCount(lista.length);
  await expect(page.locator('.ficha-versiones tr.ref')).toHaveCount(1);
  const precios = await page.evaluate(m => versionesDe(SLUG_AUTO.indexOf(m)).map(x => x.u), modelo);
  const conPrecio = precios.filter(u => u != null);
  expect(conPrecio, 'de la más barata a la más cara').toEqual([...conPrecio].sort((a, b) => a - b));
});

// Etapa 4: el selector de versión de cada columna reescribe sus filas de versión y su precio, lo guarda en la URL (~) y vuelve
// a la versión de la tabla sin dejar rastros. Solo ofrece las versiones con su equipamiento cargado (nunca las `pend`).
test('el selector de versión cambia la columna, queda en la URL y vuelve a la versión de la tabla', async ({ page }) => {
  // Un modelo con una versión cuyo ACC u otra fila de equipamiento dice otra cosa que la de la tabla.
  const caso = Object.entries(JS.versiones).map(([v, x]) => {
    const fila = Object.entries(x.celdas).find(([f, c]) => c !== '=ref' && FILAS.has(f) && visible(c) !== visible(FILAS.get(f)[SLUGS.indexOf(x.modelo)]));
    return fila && { v, modelo: x.modelo, fila: fila[0], celda: fila[1] };
  }).find(Boolean);
  test.skip(!caso, 'no hay una versión con una fila distinta');
  const i = SLUGS.indexOf(caso.modelo), otro = SLUGS[(i + 1) % SLUGS.length];
  const original = FILAS.get(caso.fila)[i];
  await page.goto('/index.html?autos=' + caso.modelo + ',' + otro);
  const sel = page.locator('th[data-idx="' + i + '"] .version-sel');
  const ofrecidas = await sel.locator('option').evaluateAll(os => os.map(o => o.value));
  const pend = PRECIOS[caso.modelo].filter(x => x.pend).map(x => x.v);
  expect(ofrecidas.filter(v => pend.includes(v)), 'no ofrece versiones sin equipamiento').toEqual([]);
  const celda = page.locator('#mainTable tr[data-nombre="' + caso.fila + '"] td[data-col="' + i + '"]');
  await sel.selectOption(caso.v);
  await expect(celda).toContainText(visible(caso.celda).slice(0, 20));
  await expect(page).toHaveURL(new RegExp(caso.modelo + '~'));
  const precio = PRECIOS[caso.modelo].find(x => x.v === caso.v).p;
  await expect(page.locator('th[data-idx="' + i + '"] .th-precio-val')).toContainText(visible(precio));
  // La potencia en CV sigue a la de kW, con la misma cuenta que invariantes.spec.js.
  const [kw, cv] = await page.evaluate(j => [FILA_POR_NOMBRE['Potencia total del sistema (kW)'][j + 1], FILA_POR_NOMBRE['Potencia total del sistema (CV)'][j + 1]], i);
  expect(cv).toBe(await page.evaluate(k => cvDesdeKw(k), kw));
  // Recargar con la URL deja la misma versión.
  await page.reload();
  await expect(sel).toHaveValue(caso.v);
  await expect(celda).toContainText(visible(caso.celda).slice(0, 20));
  // Volver a la versión de la tabla deja la celda y el precio como estaban, y la URL sin ~.
  await sel.selectOption(caso.modelo);
  await expect(celda).toContainText(visible(original).slice(0, 20));
  await expect(page).not.toHaveURL(/~/);
  expect(await page.evaluate(j => FILA_POR_NOMBRE['Precio de lista (versión más completa de la tabla)'][j + 1], i)).toBe(PRECIO_DATA[i]);
});

// Etapa 4: la ficha muestra las versiones con equipamiento lado a lado, solo con las filas que difieren entre ellas.
test('la ficha compara las versiones con equipamiento, solo en las filas que cambian', async ({ page }) => {
  const modelo = Object.keys(PRECIOS).find(m => PRECIOS[m].filter(x => x.ref || !x.pend).length > 2);
  test.skip(!modelo, 'no hay un modelo con tres versiones con equipamiento');
  const n = PRECIOS[modelo].filter(x => x.ref || !x.pend).length;
  await page.goto('/index.html?auto=' + modelo);
  const dif = page.locator('#fichaVersDif');
  await expect(dif.locator('thead th')).toHaveCount(n + 1);
  await expect(dif.locator('thead th.ref')).toHaveCount(1);
  // Cada fila mostrada tiene al menos dos valores distintos (como «Solo diferencias»).
  const filas = await dif.locator('tbody tr').evaluateAll(trs => trs.map(tr => [...tr.querySelectorAll('td')].map(td => td.textContent.trim())));
  expect(filas.length).toBeGreaterThan(0);
  for (const f of filas) expect(new Set(f).size, f.join(' | ')).toBeGreaterThan(1);
});

// Etapa 4 (decisión de Sebastián del 2026-11-29): en Ayudame a elegir un modelo entra por una versión que no es la de la tabla solo si
// esa versión tiene su equipamiento cargado; la tarjeta dice cuál, y la columna de la tabla queda como estaba.
test('Ayudame a elegir deja entrar un modelo por otra versión solo si tiene su equipamiento, y lo dice', async ({ page }) => {
  await page.goto('/index.html');
  const r = await page.evaluate(async () => {
    await cargarVersiones();
    // Un modelo y una franja donde entra solo una versión con datos que no es la de la tabla.
    for (let i = 0; i < CARS.length; i++){
      const l = preciosConDatos(i), ref = l.find(x => x.ref), otra = l.find(x => !x.ref);
      if (!ref || !otra || Math.abs(otra.u - ref.u) < 3000) continue;
      const presu = Math.floor(otra.u / 1000) * 1000 + '-' + (Math.floor(otra.u / 1000) * 1000 + 999);
      if (ref.u >= +presu.split('-')[0] && ref.u <= +presu.split('-')[1]) continue;
      const antes = JSON.stringify(Object.values(FILA_POR_NOMBRE).map(f => f[i + 1]));
      const resp = { ...elegirResp, presu, plazas: '', quien: '', uso: '', enchufe: '' };
      const d = elegirDesvio(i, resp), v = versionEnRango(i, ...presu.split('-').map(Number));
      const intacta = JSON.stringify(Object.values(FILA_POR_NOMBRE).map(f => f[i + 1])) === antes;
      // Una versión sin equipamiento (pend) nunca hace entrar al modelo.
      const pendEntra = preciosVersiones(i).filter(x => x.pend).some(x => preciosConDatos(i).includes(x));
      elegirCalcular(resp);
      const intacta2 = JSON.stringify(Object.values(FILA_POR_NOMBRE).map(f => f[i + 1])) === antes;
      return { i, d, v: v && v.v, otra: otra.v, intacta, intacta2, pendEntra };
    }
    return null;
  });
  test.skip(!r, 'no hay un modelo con una versión con datos lejos de la de la tabla');
  expect(r.d).toBe(0);
  expect(r.v).toBe(r.otra);
  expect(r.pendEntra).toBe(false);
  expect(r.intacta && r.intacta2, 'la columna vuelve a sus datos').toBe(true);
});

// Etapa 4: el Presupuesto del panel deja entrar un modelo por una versión con equipamiento, y al comparar la columna muestra esa versión.
test('el Presupuesto del panel entra por versión y la comparación muestra la versión que entra', async ({ page }) => {
  await page.goto('/index.html?tabla');
  const caso = await page.evaluate(async () => {
    await cargarVersiones();
    for (let i = 0; i < CARS.length; i++){
      const l = preciosConDatos(i), ref = l.find(x => x.ref), otra = l.find(x => !x.ref && ref && ref.u - x.u > 3000);
      if (otra) return { i, slug: otra.v, lo: Math.floor(otra.u / 1000) * 1000, hi: Math.floor(otra.u / 1000) * 1000 + 999, ref: ref.u };
    }
    return null;
  });
  test.skip(!caso, 'no hay una versión con datos más barata que la de la tabla');
  await page.evaluate(c => {
    openModal();
    const mn = document.getElementById('precioMinNum'), mx = document.getElementById('precioMaxNum');
    mn.value = c.lo; mn.dispatchEvent(new Event('change')); mx.value = c.hi; mx.dispatchEvent(new Event('change'));
  }, caso);
  expect(await page.evaluate(i => precioOk(i), caso.i)).toBe(true);
  await page.click('#compareBtn');
  await expect(page.locator('th[data-idx="' + caso.i + '"] .version-sel')).toHaveValue(caso.slug);
  await expect(page).toHaveURL(/~/);
});

// Etapa 4: una promo se compara con la lista de la versión que nombra, si es una sola versión del modelo y su lista está en dólares.
test('una promo se compara con la lista de la versión que nombra, y si nombra varias no se compara', async ({ page }) => {
  await page.goto('/index.html?tabla');
  const r = await page.evaluate(() => {
    for (let i = 0; i < CARS.length; i++){
      const l = (VERSIONES_PRECIO[SLUG_AUTO[i]] || []).filter(x => !x.ref && /^USD [\d.]+$/.test(visiblePrecio(x.p)));
      const unica = l.find(x => l.filter(y => y.n.toLowerCase().includes(x.n.toLowerCase())).length === 1);
      if (!unica) continue;
      const v = promoVersion({ version: unica.n, precio: { moneda: 'USD', monto: 1 } }, i);
      const marca = CARS[i].brand.toLowerCase().match(/[a-z0-9.]+/)[0];
      const varias = promoVersion({ version: '', precio: { moneda: 'USD', monto: 1 } }, i);
      return { n: unica.n, lp: +visiblePrecio(unica.p).replace(/\D/g, ''), v, varias };
    }
    return null;
  });
  test.skip(!r, 'no hay una versión en dólares');
  expect(r.v).toEqual({ ref: false, n: r.n, lp: r.lp });
  expect(r.varias).toBeNull();
});

// Historial por versión (etapa 4): herramientas-precios.py registra cada versión en «versiones» de precios-historial.json, y la
// ficha dice el precio anterior solo si la lista cambió al menos un 1% en la misma moneda.
test('cada versión con precio está en el historial, y la ficha dice el precio anterior', async ({ page }) => {
  const PH = JSON.parse(fs.readFileSync(path.join(RAIZ, 'precios-historial.json'), 'utf8'));
  for (const L of Object.values(PRECIOS)) for (const x of L) {
    if (x.ref || !/\d/.test(visible(x.p))) continue;
    expect(PH.versiones && PH.versiones[x.v], x.v).toBeTruthy();
  }
  const modelo = Object.keys(PRECIOS).find(m => PRECIOS[m].some(x => !x.ref && /^USD [\d.]+$/.test(visible(x.p))));
  const v = PRECIOS[modelo].find(x => !x.ref && /^USD [\d.]+$/.test(visible(x.p)));
  const n = parseInt(visible(v.p).slice(4).replace(/\./g, ''), 10);
  const chico = PRECIOS[modelo].find(x => !x.ref && x !== v && /^USD [\d.]+$/.test(visible(x.p)));
  const falso = { ...PH, versiones: { ...PH.versiones, [v.v]: [{ desde: null, moneda: 'USD', monto: n - 2000 }, { desde: '2026-11-01', moneda: 'USD', monto: n }] } };
  if (chico) { const c = parseInt(visible(chico.p).slice(4).replace(/\./g, ''), 10); falso.versiones[chico.v] = [{ desde: null, moneda: 'USD', monto: c - 10 }, { desde: '2026-11-01', moneda: 'USD', monto: c }]; }
  await page.route('**/precios-historial.json', r => r.fulfill({ json: falso }));
  await page.goto('/index.html?auto=' + modelo);
  await expect(page.locator(`.ficha-vers tr[data-v="${v.v}"] .vers-antes`)).toHaveText(`Subió desde el 1/11/2026; antes, USD ${(n - 2000).toLocaleString('es-AR')}`);
  if (chico) await expect(page.locator(`.ficha-vers tr[data-v="${chico.v}"] .vers-antes`)).toHaveCount(0);
});

// Páginas estáticas por versión (etapa 4, decisión 6): herramientas-paginas.py arma autos/<versión>.html para cada versión con
// equipamiento que no es la de la tabla, con sus celdas, la suma al sitemap y la linkea desde la página del modelo.
test('cada versión con equipamiento tiene su página, en el sitemap y linkeada desde el modelo', () => {
  const sitemap = fs.readFileSync(path.join(RAIZ, 'sitemap.xml'), 'utf8');
  let n = 0;
  for (const [modelo, L] of Object.entries(PRECIOS)) for (const x of L) {
    if (x.ref || x.pend || !JS.versiones[x.v]) continue;
    n++;
    const ruta = path.join(RAIZ, 'autos', x.v + '.html');
    expect(fs.existsSync(ruta), x.v).toBe(true);
    const pag = fs.readFileSync(ruta, 'utf8');
    expect(pag, x.v).toContain('<link rel="canonical" href="https://autograma.vercel.app/autos/' + x.v + '">');
    expect(pag, x.v).toContain('href="/?autos=' + modelo + '~');
    expect(pag, x.v).toContain(visible(x.p));
    expect(sitemap, x.v).toContain('/autos/' + x.v + '</loc>');
    expect(fs.readFileSync(path.join(RAIZ, 'autos', modelo + '.html'), 'utf8'), x.v).toContain('href="/autos/' + x.v + '"');
  }
  expect(n).toBeGreaterThan(0);
  for (const L of Object.values(PRECIOS)) for (const x of L) if (x.pend) expect(fs.existsSync(path.join(RAIZ, 'autos', x.v + '.html')), x.v).toBe(false);
});
