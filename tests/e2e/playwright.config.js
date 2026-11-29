// Suite e2e del comparativo. Corre contra el index.html LOCAL del repo, servido
// por un http.server (no file://, para que las fotos del carrusel resuelvan igual
// que en Vercel).
//
// Usa el Chrome instalado en la máquina (channel: 'chrome') para no bajar
// navegadores: `npx playwright install` no hace falta.
const path = require('path');
const { defineConfig } = require('@playwright/test');
const { PY } = require('./python');

const RAIZ = process.env.AUTOLOFY_RAIZ || path.resolve(__dirname, '../..');
const PUERTO = 4173;

module.exports = defineConfig({
  testDir: __dirname,
  timeout: 20_000,
  expect: { timeout: 5_000 },
  fullyParallel: true,
  // En la computadora, como mucho 3 a la vez: cada uno abre un Chrome con la página entera (4,3 MB, más de
  // 80.000 elementos). Con los 8 que Playwright elige en una máquina de 16 núcleos y poca memoria libre, las
  // páginas no cargaban en 15 s y fallaban más de 350 tests sin que el sitio tuviera nada roto. GitHub Actions
  // sigue con su número de siempre.
  workers: process.env.CI ? undefined : 3,
  reporter: [['list']],
  use: {
    baseURL: `http://127.0.0.1:${PUERTO}`,
    channel: 'chrome',
    headless: true,
    actionTimeout: 5_000,
    navigationTimeout: 15_000,
    // Microsoft Clarity no se carga en los tests: las corridas ensuciarían las métricas del sitio
    // y su script cambia los tiempos (los tests del botón Atrás fallaban en celular).
    launchOptions: { args: ['--host-resolver-rules=MAP *.clarity.ms ~NOTFOUND'] },
  },
  webServer: {
    command: `${PY} "${path.join(__dirname, 'servidor.py')}" ${PUERTO} "${RAIZ}"`,
    url: `http://127.0.0.1:${PUERTO}/index.html`,
    timeout: 15_000,
    reuseExistingServer: false,
  },
  projects: [
    { name: 'escritorio', use: { viewport: { width: 1280, height: 800 } } },
    { name: 'celular', use: { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true } },
  ],
});
