// Lectura del index.html tal como lo describe CLAUDE.md: DATA es JSON válido,
// CARS no (keys sin comillas), así que se lee por regex.
const fs = require('fs');
const path = require('path');

const RAIZ = process.env.AUTOLOFY_RAIZ || path.resolve(__dirname, '../..');
const INDEX = path.join(RAIZ, 'index.html');

function leerIndex() {
  const html = fs.readFileSync(INDEX, 'utf8');

  const ini = html.indexOf('const DATA = [');
  const fin = html.indexOf('];', ini);
  const DATA = JSON.parse(html.slice(ini + 'const DATA = '.length, fin + 1));

  const bloqueCars = /const CARS = \[([\s\S]*?)\];/.exec(html)[1];
  const CARS = [...bloqueCars.matchAll(/\{name:"([^"]+)"[^}]*\}/g)].map(m => {
    const campo = k => (new RegExp(k + ':"([^"]*)"').exec(m[0]) || [])[1];
    return {
      name: m[1], short: campo('short'), type: campo('type'), size: campo('size'),
      brand: campo('brand'), body: campo('body'), status: campo('status'),
    };
  });

  const bloquePctl = /const PCTL_DIR = (\{[\s\S]*?\});/.exec(html)[1];
  const PCTL_DIR = JSON.parse(bloquePctl);

  const SLUGS = [...html.matchAll(/<img class="car-photo" data-slug="([^"]+)"/g)].map(m => m[1]);

  return { html, DATA, CARS, PCTL_DIR, SLUGS, filas: DATA.flatMap(([, filas]) => filas) };
}

// Errores de consola y excepciones no atrapadas. Se juntan desde antes de navegar
// porque un script roto falla en la carga, no después.
function vigilarErrores(page) {
  const errores = [];
  page.on('pageerror', e => errores.push(`pageerror: ${e.message}`));
  page.on('console', m => {
    if (m.type() !== 'error') return;
    // El navegador pide /favicon.ico por su cuenta y la página no declara ninguno:
    // ese 404 no es un error de la página.
    if (/\/favicon\.ico$/.test(m.location().url)) return;
    // Clarity está bloqueado en los tests (playwright.config.js): su script no carga, a propósito.
    if (/\.clarity\.ms\//.test(m.location().url)) return;
    errores.push(`console: ${m.text()} (${m.location().url})`);
  });
  return errores;
}

// Filas visibles de la tabla (sin las de categoría).
const FILAS_DATOS = '#mainTable tbody tr:not(.cat-row):not(.hidden):not([data-oculta])';
const FILAS_CAT = '#mainTable tbody tr.cat-row:not(.hidden)';

// Cantidad de filas de datos, leída de DATA: las specs de comportamiento no la
// fijan a mano (invariantes.spec.js sí, porque ahí es justamente lo que se controla).
// El precio de lista no va en el cuerpo de la tabla: se dibuja debajo del nombre de cada auto (issue #89), así que el cuerpo
// tiene una fila menos que DATA.
const N_FILAS = leerIndex().filas.length - 1;

// En el celular, Concesionarios, Grupos y el tema van dentro de «Más» (issue #200): se abre antes de tocarlos.
async function abrirGeneral(page) {
  const mas = page.locator('#masBtn');
  if (await mas.isVisible() && (await mas.getAttribute('aria-expanded')) !== 'true') await mas.click();
}

// En el celular, el orden, las barras, «Plegar todo» y «Cómo leer los datos» van detrás de «Herramientas» (2026-11-26).
async function abrirHerramientas(page) {
  const b = page.locator('#herrBtn');
  if (await b.isVisible() && (await b.getAttribute('aria-expanded')) !== 'true') await b.click();
}

// En el celular, el resumen de una comparación es un renglón que se abre al tocarlo (2026-11-27).
async function abrirDiferencias(page) {
  const b = page.locator('#difBox .dif-resumen');
  if (await b.isVisible() && (await b.getAttribute('aria-expanded')) !== 'true') await b.click();
}

// Ayudame a elegir no sugiere nada hasta que estén respondidas plazas, uso y carga (issue #261): los tests que miran las
// sugerencias las responden con esto.
async function responderClave(page, r = { plazas: '5', uso: 'mixto', enchufe: 'nose' }) {
  await page.waitForSelector('#elegirHoja .elegir-preg', { state: 'attached' });
  await page.evaluate(r => { Object.assign(elegirResp, r); try { localStorage.setItem('elegir', JSON.stringify(elegirResp)); } catch (e) {} pintarElegir(); }, r);
}

module.exports = { leerIndex, responderClave, vigilarErrores, abrirGeneral, abrirHerramientas, abrirDiferencias, FILAS_DATOS, FILAS_CAT, N_FILAS };
