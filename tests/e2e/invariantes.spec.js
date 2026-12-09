// Las 6 invariantes de CLAUDE.md, leídas del HTML crudo (sin navegador).
// Un desajuste de a uno rompe la tabla en silencio, así que esto es lo primero
// que tiene que fallar.
const { test, expect } = require('@playwright/test');
const { leerIndex } = require('./helpers');

const { html, DATA, CARS, filas } = leerIndex();
const N = CARS.length;

test.describe('invariantes del index.html', () => {
  test.beforeEach(({ }, info) => test.skip(info.project.name !== 'escritorio', 'no dependen del viewport'));

  test('DATA parsea y tiene 107 filas en 17 categorías (la de Precio no se dibuja en la tabla: 16 y 106 filas en el cuerpo)', () => {
    expect(DATA).toHaveLength(17);   // 14 hasta el 2026-11-01: + Respaldo, Origen y Ventas en Argentina (issue #89)
    expect(filas).toHaveLength(107);   // 106 hasta el 2026-11-22: + potencia en CV (issue #210); 105 hasta el 2026-11-15: + frenos; 104 hasta el 2026-11-07: + cupo de importación con arancel 0%; 101 hasta el 2026-10-29: + patentamientos 2025, 2024 y 2023; 92 hasta el 2026-10-04: + potencia total, garantías, origen, grupo e importador; 98 hasta el 2026-10-08: + patentamientos y NCAP; 100 hasta el 2026-10-11: + tracción
  });

  test('CARS: cada auto tiene los 7 campos con valores válidos', () => {
    const VALIDOS = {
      type: ['ice', 'hev', 'mhev', 'phev', 'ev', 'tbd'],
      size: ['xl', 'big', 'mid', 'compact', 'mini', 'dep', 'nd'],
      body: ['SUV', 'Crossover', 'Sedán', 'Hatchback', 'Minivan', 'Pickup', 'Convertible', 'Coupé'],
      status: ['venta', 'preventa', 'nolanzado', 'discontinuado'],
    };
    for (const car of CARS) {
      expect(car.short, car.name).toBeTruthy();
      expect(car.brand, car.name).toBeTruthy();
      for (const [campo, ok] of Object.entries(VALIDOS)) expect(ok, `${car.name}.${campo}`).toContain(car[campo]);
    }
  });

  test('1. cada fila de DATA tiene N+1 elementos', () => {
    for (const fila of filas) expect(fila, fila[0]).toHaveLength(N + 1);
  });

  test('2 y 3. el thead tiene un solo feat-col y N <th> de auto', () => {
    const thead = html.slice(html.indexOf('<thead'), html.indexOf('</thead>'));
    const th = thead.match(/<th[\s>]/g) || [];            // no cuenta <thead>
    const feat = thead.match(/<th class="feat-col"/g) || [];
    expect(feat).toHaveLength(1);
    expect(th.length - feat.length).toBe(N);
  });

  test('4. los dos <colgroup> tienen N col-data', () => {
    const grupos = [...html.matchAll(/<colgroup>([\s\S]*?)<\/colgroup>/g)].map(m => m[1]);
    expect(grupos).toHaveLength(2);                        // #theadTable y #mainTable
    for (const g of grupos) expect(g.match(/class="col-data"/g)).toHaveLength(N);
  });

  test('5. el colspan de las filas de categoría es N+1', () => {
    const colspans = [...new Set([...html.matchAll(/colspan="(\d+)"/g)].map(m => m[1]))];
    expect(colspans).toEqual([String(N + 1)]);
  });

  test('6. ninguna celda con "|" sin prefijo NR:/NOTE:/EXT:/DET:', () => {
    const malas = filas.flatMap(f => f.slice(1).filter(v => v.includes('|') && !/^(NR|NOTE|EXT|DET):/.test(v)).map(v => `${f[0]}: ${v}`));
    expect(malas).toEqual([]);
  });

  // Los centinelas (YES, NO, OPT, ND) solo se interpretan si la celda es EXACTAMENTE
  // eso. Con texto al lado, la celda muestra la palabra cruda: va "Sí (…)", "No (…)",
  // "Opcional (…)" o "s/d (…)".
  test('valores con texto en castellano: ningún centinela seguido de texto', () => {
    const malas = filas.flatMap(f => f.slice(1).filter(v => /^(YES|NO|OPT|ND)\b(?!$)/.test(v)).map(v => `${f[0]}: ${v}`));
    expect(malas).toEqual([]);
  });

  // El segmento se asigna por largo (regla anotada arriba de CARS, 2026-10-03).
  const largoDe = i => {
    const v = filas.find(f => f[0] === 'Longitud (mm)')[i + 1];
    if (/^NR:|^ND$/.test(v)) return null;
    const m = /\d+/.exec(v.replace(/^(NOTE|EXT|DET):/, '').split('|')[0]);
    return m ? Number(m[0]) : null;
  };
  const ejesDe = i => {
    const v = filas.find(f => f[0] === 'Distancia entre ejes (mm)')[i + 1];
    if (/^NR:|^ND$/.test(v)) return null;
    const m = /\d+/.exec(v.replace(/^(NOTE|EXT|DET):/, '').split('|')[0]);
    return m ? Number(m[0]) : null;
  };
  const asientosDe = i => {
    const v = filas.find(f => f[0] === 'Número de asientos')[i + 1];
    if (/^NR:|^ND$/.test(v)) return null;
    const m = /\d+/.exec(v.replace(/^(NOTE|EXT|DET):/, '').split('|')[0]);
    return m ? Number(m[0]) : null;
  };
  // Muy grande (xl): 4825 mm o más Y (6+ asientos o pickup). Decisión del usuario, 2026-10-04.
  // Letras del mercado (2026-10-30, pedido de Mati): mini = A, compact = B, mid = C, big = D.
  // SUV y crossover por largo: B < 4400 ≤ C < 4700 ≤ D. Hatchback por distancia entre ejes: A < 2450 ≤ B < 2600 ≤ C
  // (y B si mide menos de 4200 de largo: los eléctricos chicos tienen ejes largos). Sedán: B < 2660 ≤ C < 2800 ≤ D.
  const esSuv = i => ['SUV', 'Crossover'].includes(CARS[i].body);
  // Issue #184 (2026-11-11): pickups en cuatro clases por largo (chica < 4600 ≤ compacta < 5200 ≤ mediana < 5700 ≤ full-size),
  // coupés y descapotables sin tamaño («dep», Deportivo), y los BJ30 siguen la regla (sin excepciones).
  const SEGMENTO = (l, i) => ['Coupé', 'Convertible'].includes(CARS[i].body) ? 'dep'
    : esSuv(i) ? (l < 4400 ? 'compact' : l < 4700 ? 'mid' : (l >= 4825 && (asientosDe(i) || 0) >= 6) ? 'xl' : 'big')
    : CARS[i].body === 'Pickup' ? (l < 4600 ? 'compact' : l < 5200 ? 'mid' : l < 5700 ? 'big' : 'xl')
    : CARS[i].body === 'Hatchback' && ejesDe(i) ? (ejesDe(i) < 2450 ? 'mini' : (ejesDe(i) < 2600 || l < 4200) ? 'compact' : 'mid')
    : CARS[i].body === 'Sedán' && ejesDe(i) ? (ejesDe(i) < 2660 ? 'compact' : ejesDe(i) < 2800 ? 'mid' : 'big')
    : l < 4150 ? 'mini' : l < 4515 ? 'compact' : l < 4714 ? 'mid'
    : (l >= 4825 && (asientosDe(i) || 0) >= 6) ? 'xl' : 'big';

  test('ningún auto con largo cargado queda sin segmento', () => {
    const sinSegmento = CARS.filter((c, i) => c.size === 'nd' && largoDe(i) !== null).map(c => c.name);
    expect(sinSegmento).toEqual([]);
  });

  test('el segmento sigue la regla de largo', () => {
    const distintos = CARS.map((c, i) => ({ c, l: largoDe(i) }))
      .map((x, i) => ({ ...x, i }))
      .filter(({ c, l, i }) => l !== null && c.size !== 'nd' && SEGMENTO(l, i) !== c.size)
      .map(({ c, l, i }) => `${c.name}: ${l} mm figura "${c.size}", por la regla sería "${SEGMENTO(l, i)}"`);
    expect(distintos).toEqual([]);
  });

  test('los conteos en texto coinciden con N', () => {
    expect(html).toContain(`<p id="headerSubtitle">${N} autos`);
    expect(html).toMatch(new RegExp(`<span id="summaryText"[^>]*>${N} autos, todos incluidos`));
    expect(html).toMatch(new RegExp(`\\(${N} autos\\)\\s*\\n\\s*const CARS`));
  });

  test('la potencia en CV sale de la de kW, celda por celda (issue #210)', () => {
    // La fila de CV no se carga a mano: es la de kW en otra unidad (1 CV = 0,7355 kW), con el mismo
    // origen (NR, NOTE, EXT; lo confirmado va DET con la cuenta) y la misma explicación detrás.
    const kw = filas.find(f => f[0] === 'Potencia total del sistema (kW)');
    const cv = filas.find(f => f[0] === 'Potencia total del sistema (CV)');
    expect(filas.indexOf(cv)).toBe(filas.indexOf(kw) - 1);
    const num = t => parseFloat(t.replace(/\./g, '').replace(',', '.'));
    for (let i = 1; i <= N; i++){
      const k = kw[i], c = cv[i];
      if (k.startsWith('NR:')) { expect(c).toBe(k); continue; }
      const pre = (k.match(/^(NOTE|EXT|DET):/) || [, 'DET'])[1];
      const resto = k.replace(/^(NOTE|EXT|DET):/, '');
      const [vis, ...exp] = resto.split('|');
      const [, kwTxt, cola] = vis.match(/^(\d[\d.,]*)(.*)$/);
      const esperado = Math.round(num(kwTxt) / 0.73549875).toLocaleString('es-AR');
      const detalle = ['Calculado desde los ' + kwTxt + ' kW de la ficha (1 CV = 0,7355 kW).', ...(exp.length ? [exp.join('|')] : [])].join(' ');
      expect(c, CARS[i - 1].name).toBe(pre + ':' + esperado + cola + '|' + detalle);
    }
  });
});
