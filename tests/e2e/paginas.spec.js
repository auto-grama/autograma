// Páginas estáticas por auto (2026-10-06): autos/<slug>.html, sitemap.xml, robots.txt y la
// lista de links del pie salen de index.html con herramientas-paginas.py. Si alguien cambia
// un dato y no las regenera, Google muestra el viejo: este test lo frena.
const fs = require('fs');
const path = require('path');
const { execFileSync } = require('child_process');
const { test, expect } = require('@playwright/test');
const { PY, PY_ENV } = require('./python');

const RAIZ = process.env.AUTOLOFY_RAIZ || path.resolve(__dirname, '../..');

test('las páginas por auto están al día con index.html', ({ }, info) => {
  test.skip(info.project.name !== 'escritorio', 'no depende del viewport');
  const out = execFileSync(PY, [path.join(RAIZ, 'herramientas-paginas.py'), '--check'], { encoding: 'utf8', env: PY_ENV });
  expect(out).toContain('al día');
});

test('la página de un auto tiene título, descripción, foto, datos estructurados y su ficha', async ({ page }) => {
  await page.goto('/autos/chery-tiggo-7-pro-phev.html');
  await expect(page).toHaveTitle(/^Chery Tiggo 7 Pro PHEV: precio, ficha técnica/);
  await expect(page.locator('meta[name="description"]')).toHaveAttribute('content', /híbrido enchufable/);
  await expect(page.locator('link[rel="canonical"]')).toHaveAttribute('href', 'https://autograma.vercel.app/autos/chery-tiggo-7-pro-phev');
  const ld = JSON.parse(await page.locator('script[type="application/ld+json"]').textContent());
  expect(ld['@type']).toBe('Car');
  expect(ld.brand.name).toBe('Chery');
  await expect(page.locator('main table tr')).toHaveCount(107);   // 106 hasta el 2026-11-22: + potencia en CV (issue #210)
  await expect(page.locator('main tr', { hasText: 'Longitud (mm)' })).toContainText('4553');
  await expect(page.locator('a.cta')).toHaveAttribute('href', '/?auto=chery-tiggo-7-pro-phev');
  expect(await page.locator('figure img').first().evaluate(i => i.complete && i.naturalWidth > 0)).toBe(true);
  // Todas las fotos del auto (2026-11-06): la portada y, debajo, las demás con su vista; la cantidad es la de FOTOS_POR_AUTO.
  const html = fs.readFileSync(path.join(__dirname, '..', '..', 'index.html'), 'utf8');
  const n = JSON.parse(html.match(/const FOTOS_POR_AUTO = (\{.*?\});\n/)[1])['chery-tiggo-7-pro-phev'];
  expect(n).toBeGreaterThan(1);
  await expect(page.locator('figure img')).toHaveCount(n);
  await expect(page.locator('.galeria h2')).toHaveText('Más fotos');
});

// Un cambio de precio de menos del 1% no se informa nunca (2026-10-18, pedido del usuario): ni como
// baja ni como suba de la lista, ni como oferta a menos del 1% de la lista.
test('el RSS y Novedades no informan cambios de precio de menos del 1%', async ({}, info) => {
  test.skip(info.project.name !== 'escritorio', 'no depende del viewport');
  const fs = require('fs');
  const archivos = fs.readdirSync(path.join(RAIZ, 'autos')).filter(f => f.endsWith('.xml')).map(f => path.join(RAIZ, 'autos', f))
    .concat([path.join(RAIZ, 'novedades.xml'), path.join(RAIZ, 'novedades.html')]);
  const num = t => +t.replace(/\./g, '');
  const chicos = [];
  for (const f of archivos) {
    const t = fs.readFileSync(f, 'utf8');
    for (const m of t.matchAll(/(?:Bajó|Subió) el [^:<]+: USD ([\d.]+) → USD ([\d.]+)/g)) {
      const a = num(m[1]), b = num(m[2]);
      if (Math.abs(b - a) < 0.01 * a) chicos.push(path.basename(f) + ': ' + m[0]);
    }
  }
  expect(chicos).toEqual([]);
  expect(fs.readFileSync(path.join(RAIZ, 'autos/changan-cs55-plus.xml'), 'utf8')).not.toContain('USD 32.000 → USD 31.990');
});

test('cada auto tiene su RSS válido, y su página lo anuncia', async ({ page }, info) => {
  test.skip(info.project.name !== 'escritorio', 'no depende del viewport');
  const fs = require('fs');
  const autos = fs.readdirSync(path.join(RAIZ, 'autos'));
  // Cada modelo tiene su RSS; las páginas de versión (etapa 4 del issue #224) no: sus cambios van en el RSS del modelo.
  const { SLUGS } = require('./helpers').leerIndex();
  expect(autos.filter(f => f.endsWith('.xml')).sort()).toEqual(SLUGS.map(s => s + '.xml').sort());
  const rss = fs.readFileSync(path.join(RAIZ, 'autos/byd-song-pro.xml'), 'utf8');
  expect(rss).toMatch(/^<\?xml version="1.0" encoding="UTF-8"\?>\n<rss version="2.0"><channel>/);
  await page.goto('/autos/byd-song-pro.html');
  await expect(page.locator('link[rel="alternate"][type="application/rss+xml"]')).toHaveAttribute('href', '/autos/byd-song-pro.xml');
  const ok = await page.evaluate(async () => {
    const t = await (await fetch('/autos/byd-song-pro.xml')).text();
    const x = new DOMParser().parseFromString(t, 'application/xml');
    return !x.querySelector('parsererror') && x.querySelectorAll('channel > title').length === 1;
  });
  expect(ok).toBe(true);
});

test('comparaciones "X vs Y": están en el sitemap, muestran las diferencias y las enlazan las páginas de los dos autos', async ({ page }, info) => {
  test.skip(info.project.name !== 'escritorio', 'no depende del viewport');
  const fs = require('fs');
  const urls = [...fs.readFileSync(path.join(RAIZ, 'sitemap.xml'), 'utf8').matchAll(/\/comparar\/([a-z0-9-]+)-vs-([a-z0-9-]+)</g)];
  expect(urls.length).toBeGreaterThan(50);
  const [, a, b] = urls.find(u => u[1] === 'baic-bj40-pro' && u[2] === 'gwm-tank-300') || urls[0];
  await page.goto(`/comparar/${a}-vs-${b}.html`);
  await expect(page.locator('h1')).toContainText(' vs ');
  await expect(page.locator('link[rel="canonical"]')).toHaveAttribute('href', `https://autograma.vercel.app/comparar/${a}-vs-${b}`);
  await expect(page.locator('a.cta')).toHaveAttribute('href', `/?autos=${a},${b}`);
  expect(await page.locator('tbody tr:not(.cat)').count()).toBeGreaterThan(10);
  // Solo filas distintas: en ninguna los dos autos dicen lo mismo.
  const iguales = await page.locator('tbody tr:not(.cat)').evaluateAll(trs => trs.filter(tr => {
    const td = tr.querySelectorAll('td'); return td[0].firstChild.textContent === td[1].firstChild.textContent; }).length);
  expect(iguales).toBe(0);
  for (const s of [a, b]){
    await page.goto(`/autos/${s}.html`);
    await expect(page.locator(`ul.vs a[href="/comparar/${a}-vs-${b}"]`)).toHaveCount(1);
  }
});

test('"Quién hace esto": existe, está en el sitemap y el pie del comparativo la linkea', async ({ page }, info) => {
  test.skip(info.project.name !== 'escritorio', 'no depende del viewport');
  const fs = require('fs');
  expect(fs.readFileSync(path.join(RAIZ, 'sitemap.xml'), 'utf8')).toContain('/quien-hace-esto<');
  await page.goto('/quien-hace-esto.html');
  await expect(page.locator('h1')).toHaveText('Quién hace esto');
  await expect(page.locator('main')).toContainText('No tengo ninguna relación comercial');
  await page.goto('/index.html?todos');
  await expect(page.locator('footer a[href="/quien-hace-esto"]')).toHaveCount(1);
});

test('la página dice que no hay publicidad y que mide con Clarity: que siga siendo cierto', ({ }, info) => {
  test.skip(info.project.name !== 'escritorio', 'no depende del viewport');
  // Clarity es la única medición (2026-11-04). Si se suma otra, hay que cambiar "Privacidad" en herramientas-paginas.py (quien()).
  const fs = require('fs');
  const html = fs.readFileSync(path.join(RAIZ, 'index.html'), 'utf8');
  for (const t of ['googletagmanager', 'google-analytics', 'gtag(', 'adsbygoogle', '_vercel/insights', 'speed-insights', 'plausible.io', 'hotjar', 'fbq(', 'umami'])
    expect(html.includes(t), t).toBe(false);
  expect(html.includes('clarity.ms'), 'clarity.ms').toBe(true);
  const quien = fs.readFileSync(path.join(RAIZ, 'quien-hace-esto.html'), 'utf8');
  expect(quien).toContain('Microsoft Clarity');
});

// Ícono de la pantalla de inicio (2026-11-27, pedido de Mati): iOS no usa el favicon SVG y, sin un PNG, el iPhone
// mostraba una «A» en vez del isologo. Todas las páginas lo anuncian y el archivo es un PNG de 180 × 180.
test('el iPhone tiene el isologo para la pantalla de inicio en todas las páginas', async ({ page }, info) => {
  test.skip(info.project.name !== 'escritorio', 'no depende del viewport');
  const png = fs.readFileSync(path.join(RAIZ, 'apple-touch-icon.png'));
  expect(png.subarray(1, 4).toString()).toBe('PNG');
  expect([png.readUInt32BE(16), png.readUInt32BE(20)]).toEqual([180, 180]);
  for (const url of ['/index.html?todos', '/autos/chery-tiggo-7-pro-phev.html', '/novedades.html', '/quien-hace-esto.html']) {
    await page.goto(url);
    await expect(page.locator('link[rel="apple-touch-icon"]'), url).toHaveAttribute('href', '/apple-touch-icon.png');
    await expect(page.locator('meta[name="apple-mobile-web-app-title"]'), url).toHaveAttribute('content', 'Autograma');
    await expect(page.locator('link[rel="manifest"]'), url).toHaveAttribute('href', '/manifest.webmanifest');
  }
  const r = await page.request.get('/apple-touch-icon.png');
  expect(r.ok()).toBe(true);
  // Chrome en Android y en la computadora toma el ícono del manifest: cada uno existe y mide lo que dice.
  const man = JSON.parse(fs.readFileSync(path.join(RAIZ, 'manifest.webmanifest'), 'utf8'));
  expect(man.short_name).toBe('Autograma');
  expect(man.icons.some(i => i.purpose === 'maskable')).toBe(true);
  for (const ic of man.icons) {
    const f = fs.readFileSync(path.join(RAIZ, ic.src.slice(1)));
    expect(`${f.readUInt32BE(16)}x${f.readUInt32BE(20)}`, ic.src).toBe(ic.sizes);
  }
});
