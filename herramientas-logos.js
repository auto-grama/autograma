#!/usr/bin/env node
// Logos sin margen vacío (2026-12-10, pedido de Mati: el de Arcfox ocupaba el 17% de su archivo y en la lista de marcas
// se veía chiquito, rodeado de blanco). Todo logo e isologo del sitio va con muy poco margen: si la fuente lo trae con
// mucho aire alrededor, se recorta ese aire y el logo se agranda solo, porque el CSS le da la misma altura.
//
// Qué hace, por archivo de logos/:
//   1. Dibuja el logo en un canvas (los SVG con una escala conocida) y busca el recuadro de lo que está dibujado.
//      Vacío = transparente, o el color de las cuatro esquinas si son opacas e iguales (un fondo liso).
//   2. Si algún lado tiene más de LIMITE de margen, lo recorta a ese recuadro más un respiro de PAD.
//      SVG: cambia el viewBox (y width/height si los tiene); el dibujo no se toca. PNG: recorta la imagen.
// Nunca recorta el dibujo, nunca lo recolorea ni lo redibuja: solo saca el margen vacío.
//
//   node herramientas-logos.js              recorta los que tienen margen de más
//   node herramientas-logos.js --check      no escribe nada; sale con 1 si alguno tiene margen de más
//   node herramientas-logos.js --dir OTRA   trabaja sobre otra carpeta (para probar sobre una copia)
//   node herramientas-logos.js arcfox.png   solo esos archivos
const fs = require('fs');
const path = require('path');
const { chromium } = require('./tests/e2e/node_modules/playwright');

const LIMITE = 0.015;   // margen máximo por lado, como fracción del lado del archivo
const PAD = 0.01;       // respiro que queda, como fracción del lado más corto del dibujo (para no comerse el borde suavizado)
const PX = 2;           // o, en un archivo chico, hasta 2 píxeles por lado

const args = process.argv.slice(2);
const CHECK = args.includes('--check');
const iDir = args.indexOf('--dir');
const DIR = path.resolve(iDir >= 0 ? args[iDir + 1] : path.join(__dirname, 'logos'));
const SOLO = args.filter((a, i) => !a.startsWith('--') && (iDir < 0 || i !== iDir + 1)).map(a => path.basename(a));

const rootTag = t => (/<svg\b[^>]*>/i.exec(t) || [null])[0];
const attr = (tag, n) => { const m = new RegExp('\\s' + n + '\\s*=\\s*["\']([^"\']*)["\']', 'i').exec(tag); return m ? m[1] : null; };
const num = v => +(+v).toFixed(3);

// Lo que corre en la página: dibuja, mide y (para PNG) recorta.
async function medir(page, url, W, H, recorte){
  return page.evaluate(async ({ url, W, H, recorte }) => {
    const img = new Image(); img.src = url; await img.decode();
    const w = W || img.naturalWidth, h = H || img.naturalHeight;
    const c = document.createElement('canvas'); c.width = w; c.height = h;
    const x = c.getContext('2d'); x.drawImage(img, 0, 0, w, h);
    if (recorte){
      const [rx, ry, rw, rh] = recorte;
      const c2 = document.createElement('canvas'); c2.width = rw; c2.height = rh;
      c2.getContext('2d').drawImage(c, rx, ry, rw, rh, 0, 0, rw, rh);
      return { png: c2.toDataURL('image/png') };
    }
    const d = x.getImageData(0, 0, w, h).data;
    const px = (i, j) => { const o = (j * w + i) * 4; return [d[o], d[o + 1], d[o + 2], d[o + 3]]; };
    const esq = [px(0, 0), px(w - 1, 0), px(0, h - 1), px(w - 1, h - 1)];
    const dist = (a, b) => Math.max(Math.abs(a[0] - b[0]), Math.abs(a[1] - b[1]), Math.abs(a[2] - b[2]));
    const fondo = esq.every(e => e[3] > 245) && esq.every(e => dist(e, esq[0]) < 12) ? esq[0] : null;
    let x0 = w, y0 = h, x1 = -1, y1 = -1;
    for (let j = 0; j < h; j++) for (let i = 0; i < w; i++){
      const o = (j * w + i) * 4;
      if (d[o + 3] < 16 || (fondo && dist([d[o], d[o + 1], d[o + 2]], fondo) < 24)) continue;
      if (i < x0) x0 = i; if (i > x1) x1 = i; if (j < y0) y0 = j; if (j > y1) y1 = j;
    }
    return { w, h, x0, y0, x1, y1 };
  }, { url, W, H, recorte });
}

(async () => {
  const archivos = fs.readdirSync(DIR).filter(f => /\.(svg|png)$/i.test(f) && (!SOLO.length || SOLO.includes(f))).sort();
  // El Chrome instalado, como la suite (channel: 'chrome'): en GitHub no está el navegador propio de Playwright.
  const b = await chromium.launch({ channel: 'chrome' }).catch(() => chromium.launch());
  const page = await b.newPage();
  const conMargen = [];
  for (const f of archivos){
    const ruta = path.join(DIR, f);
    const buf = fs.readFileSync(ruta);
    const esSvg = /\.svg$/i.test(f);
    let url, vb, W, H, texto, tag;
    if (esSvg){
      texto = buf.toString('utf8'); tag = rootTag(texto);
      const v = attr(tag, 'viewBox');
      vb = v ? v.trim().split(/[\s,]+/).map(Number) : [0, 0, parseFloat(attr(tag, 'width')), parseFloat(attr(tag, 'height'))];
      const k = 1600 / Math.max(vb[2], vb[3]);
      W = Math.round(vb[2] * k); H = Math.round(vb[3] * k);
      // Se dibuja una copia con el tamaño justo del viewBox, así un píxel del canvas es 1/k unidades del SVG.
      // Sin viewBox, el dibujo no se escala al cambiar width/height: se le pone el de su tamaño antes de medir.
      let t0 = tag.replace(/\s(width|height)\s*=\s*["'][^"']*["']/gi, '').replace(/<svg\b/i, '<svg width="' + W + '" height="' + H + '"');
      if (!v) t0 = t0.replace(/<svg\b/i, '<svg viewBox="' + vb.join(' ') + '"');
      const t2 = texto.replace(tag, t0);
      url = 'data:image/svg+xml;base64,' + Buffer.from(t2).toString('base64');
    } else url = 'data:image/png;base64,' + buf.toString('base64');
    // Un SVG que dibuja con <use> de un <symbol> que tiene su propio viewBox se reescala al cambiar el viewBox de la raíz:
    // no se puede recortar así (le pasó a omoda.svg, que se achicaba un poco en cada corrida). Se deja como está.
    if (esSvg && /<symbol\b[^>]*viewBox/i.test(texto)){ console.log(f.padEnd(20) + ' no se recorta: dibuja con un <symbol> con viewBox propio'); continue; }
    const r = await medir(page, url, W, H);
    if (r.x1 < 0){ console.log(f + ': no tiene nada dibujado (?), no se toca'); continue; }
    const m = [r.x0 / r.w, (r.w - 1 - r.x1) / r.w, r.y0 / r.h, (r.h - 1 - r.y1) / r.h];
    const pct = m.map(v => (v * 100).toFixed(1)).join(' / ');
    const px = [r.x0, r.w - 1 - r.x1, r.y0, r.h - 1 - r.y1];
    if (m.every((v, i) => v <= LIMITE || px[i] <= PX)){ if (!CHECK) console.log(f.padEnd(20) + ' ya está ajustado (' + pct + ' %)'); continue; }
    conMargen.push(f);
    if (CHECK){ console.log(f.padEnd(20) + ' tiene margen de más: izq/der/arr/aba ' + pct + ' %'); continue; }
    // Recuadro del dibujo con su respiro, sin salir del archivo original.
    const pad = Math.max(1, Math.round(PAD * Math.min(r.x1 - r.x0 + 1, r.y1 - r.y0 + 1)));
    const X0 = Math.max(0, r.x0 - pad), Y0 = Math.max(0, r.y0 - pad);
    const X1 = Math.min(r.w, r.x1 + 1 + pad), Y1 = Math.min(r.h, r.y1 + 1 + pad);
    if (esSvg){
      const k = W / vb[2];
      const nvb = [vb[0] + X0 / k, vb[1] + Y0 / k, (X1 - X0) / k, (Y1 - Y0) / k].map(num);
      let nt = tag;
      nt = attr(nt, 'viewBox') != null ? nt.replace(/\sviewBox\s*=\s*["'][^"']*["']/i, ' viewBox="' + nvb.join(' ') + '"')
                                       : nt.replace(/<svg\b/i, '<svg viewBox="' + nvb.join(' ') + '"');
      if (attr(nt, 'width') != null) nt = nt.replace(/\swidth\s*=\s*["'][^"']*["']/i, ' width="' + nvb[2] + '"');
      if (attr(nt, 'height') != null) nt = nt.replace(/\sheight\s*=\s*["'][^"']*["']/i, ' height="' + nvb[3] + '"');
      fs.writeFileSync(ruta, texto.replace(tag, nt));
      console.log(f.padEnd(20) + ' recortado: viewBox ' + vb.join(' ') + ' → ' + nvb.join(' ') + ' (tenía ' + pct + ' %)');
    } else {
      const out = await medir(page, url, 0, 0, [X0, Y0, X1 - X0, Y1 - Y0]);
      fs.writeFileSync(ruta, Buffer.from(out.png.split(',')[1], 'base64'));
      console.log(f.padEnd(20) + ' recortado: ' + r.w + '×' + r.h + ' → ' + (X1 - X0) + '×' + (Y1 - Y0) + ' px (tenía ' + pct + ' %)');
    }
  }
  await b.close();
  if (CHECK && conMargen.length){ console.log('\n' + conMargen.length + ' logos con margen de más. Correr: node herramientas-logos.js'); process.exit(1); }
})();
