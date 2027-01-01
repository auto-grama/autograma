#!/usr/bin/env python3
"""Genera una página estática por auto (autos/<slug>.html) con su RSS (autos/<slug>.xml), las
comparaciones "X vs Y" (comparar/<a>-vs-<b>.html), las novedades, sitemap.xml y robots.txt.

    python3 herramientas-paginas.py           # escribe las páginas
    python3 herramientas-paginas.py --check   # sale con error si alguna está desactualizada

Por qué existe (2026-10-06): la página de cada auto del comparador se arma en el navegador
(?auto=slug), así que Google no la indexa y al compartirla se ve siempre la misma vista
previa. Estas páginas salen de los mismos datos de index.html (CARS, DATA, COLORES_AR,
CREDITOS de las portadas) y no agregan ninguno: si index.html cambia, se regeneran.
Nunca editarlas a mano. tests/e2e/paginas.spec.js falla si quedaron desactualizadas.
"""
import ast
import html as H
import json
from urllib.parse import quote
from datetime import date, datetime, timezone
import os
import re
import sys

RAIZ = os.path.dirname(os.path.abspath(__file__))
SITIO = 'https://autograma.vercel.app'
# Un auto sin foto válida de la versión argentina (FOTOS_POR_AUTO = 0, 2026-10-31) no tiene fotos/<slug>-1.jpg:
# su página muestra la miniatura, que es la silueta de la carrocería, y la vista previa al compartir es og.jpg.
tiene_foto = lambda slug: os.path.exists(os.path.join(RAIZ, 'fotos', slug + '-1.jpg'))
# Huella de las fotos de cada auto (2026-11-21, pedido de Mati: en el celular se veía la foto vieja hasta un día después de
# cambiarla). Es un sha1 corto de todos sus archivos (fotos/<slug>-N.jpg, la miniatura y la mediana): cambia solo si cambia
# alguna foto de ese auto. Cada dirección de foto lleva ?v=<huella>, así el navegador baja la nueva apenas cambia y las que no
# cambian se guardan un año (vercel.json). La escribe este script en FOTO_V de index.html y en las <img> del encabezado.
def huella_fotos(slug):
    import hashlib
    d = os.path.join(RAIZ, 'fotos')
    nums = sorted((int(m.group(1)), f) for f in os.listdir(d) if (m := re.fullmatch(re.escape(slug) + r'-(\d+)\.jpg', f)))
    archivos = [os.path.join(d, f) for _, f in nums] + [os.path.join(d, sub, slug + '.jpg') for sub in ('mini', 'med')]
    h = hashlib.sha1()
    for a in archivos:
        # Con «/» también en Windows: si no, la huella cambia según el sistema que corre el script.
        if os.path.exists(a): h.update(os.path.relpath(a, d).replace(os.sep, '/').encode()); h.update(open(a, 'rb').read())
    return h.hexdigest()[:8]
_HUELLAS = {}
def fv(slug):
    if slug not in _HUELLAS: _HUELLAS[slug] = huella_fotos(slug)
    return '?v=' + _HUELLAS[slug]
img_auto = lambda slug: f'/fotos/{slug}-1.jpg{fv(slug)}' if tiene_foto(slug) else f'/fotos/mini/{slug}.jpg{fv(slug)}'
SIN_FOTO = 'Todavía no hay una foto de esta versión: es la silueta de su carrocería.'
# El formulario de sugerencias (el mismo que FORM_SUGERENCIAS del script; entry.1360569446 = Auto).
# Microsoft Clarity (2026-11-04, pedido de Mati): única excepción a "sin JS externo"; mide visitas, clics y scroll.
CLARITY_ID = 'z8m6ec1hi3'
CLARITY = ('<script>(function(c,l,a,r,i,t,y){c[a]=c[a]||function(){(c[a].q=c[a].q||[]).push(arguments)};'
           't=l.createElement(r);t.async=1;t.src="https://www.clarity.ms/tag/"+i;y=l.getElementsByTagName(r)[0];'
           f'y.parentNode.insertBefore(t,y);}})(window,document,"clarity","script","{CLARITY_ID}");</script>'
           # Marca de visitante (2026-11-09): ?soy=<nombre> etiqueta este navegador en Clarity; ?soy= la borra. Igual que en index.html.
           f"<script>try{{var p=new URLSearchParams(location.search);if(p.has('soy')){{var s=(p.get('soy')||'').toLowerCase().replace(/[^a-z]/g,'').slice(0,20);s?localStorage.setItem('autolofy_soy',s):localStorage.removeItem('autolofy_soy');p.delete('soy');history.replaceState(null,'',location.pathname+(p.toString()?'?'+p:'')+location.hash)}}var v=localStorage.getItem('autolofy_soy');if(v)clarity('set','visitante',v)}}catch(e){{}}</script>")
# Barra del sitio (2026-11-17, issue #200): la misma que index.html (logo, las tres vistas y lo general), sin JS.
# El logo sale de marca/autograma-oscuro.svg y se pinta con los colores de cada página (--ink y --accent).
def _logo_barra():
    s = open(os.path.join(RAIZ, 'marca', 'autograma-oscuro.svg'), encoding='utf-8').read().strip()
    s = s.replace(' role="img" aria-label="Autograma"', ' aria-hidden="true" focusable="false"')
    return s.replace('fill="#E7ECE8"', 'class="lg-t"').replace('fill="#2FA866"', 'class="lg-v"')
LOGO_BARRA = _logo_barra()
BARRA_CSS = ('.barra{border-bottom:1px solid var(--line)}'
             '.barra-in{max-width:1100px;margin:0 auto;padding:8px 16px;display:flex;align-items:center;flex-wrap:wrap;gap:8px 22px}'
             '.barra-marca{display:flex;flex-shrink:0}.barra-marca svg{display:block;height:36px;width:auto}'
             '.lg-t{fill:var(--ink)}.lg-v{fill:var(--logo-verde)}'
             '.barra nav{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:.9rem}'
             '.barra a{text-decoration:none}.barra nav a{color:var(--ink2)}.barra nav a[aria-current]{color:var(--ink);font-weight:700;box-shadow:inset 0 -3px 0 var(--accent)}'
             '.barra-vistas a{padding:6px 0;font-weight:600}.barra-gral{margin-left:auto}.barra-mas{display:none}'
             # En el celular (2026-11-29, como #barra de index.html): logo y «Más» en una fila, las pestañas debajo; «Más» abre lo general.
             '@media (max-width:640px){.barra-in{gap:6px 16px;position:relative}.barra-vistas{order:3;flex-basis:100%;font-size:1rem}'
             '.barra .barra-gral{display:none}.barra-mas{display:block;margin-left:auto}'
             '.barra-mas summary{list-style:none;cursor:pointer;min-height:44px;display:flex;align-items:center;padding:0 14px;border:1px solid var(--line);border-radius:8px;font-size:1rem}'
             '.barra-mas summary::-webkit-details-marker{display:none}.barra-mas summary::after{content:"";margin-left:8px;border:5px solid transparent;border-top-color:currentColor;transform:translateY(3px)}'
             '.barra-mas[open] summary::after{transform:translateY(-2px) rotate(180deg)}'
             '.barra-mas nav{position:absolute;right:16px;top:100%;z-index:10;box-shadow:0 8px 24px rgb(0 0 0 / .25);flex-direction:column;gap:0;min-width:12rem;background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:4px 0}'
             '.barra-mas nav a{display:block;padding:12px 16px;font-size:1rem}.barra-mas nav a[aria-current]{box-shadow:none;background:var(--paper)}}')
# Base de todas las páginas generadas (2027-01-01, «Carta de colores»): los mismos colores, la misma letra y las mismas placas que
# index.html. La letra va en un archivo aparte (/fuentes/archivo.woff2, la misma que index.html lleva embebida): embebida en cada una de
# las ~700 páginas sumaría unos 70 KB por página. Si no llega, queda la letra del sistema.
PLACAS = {'ice': '#D5D2CB', 'mhev': '#D3CDE0', 'hev': '#C9BDEB', 'phev': '#B3C0F5', 'ev': '#A5DDF2'}
BASE_CSS = ("@font-face{font-family:Archivo;font-weight:400 700;font-stretch:75% 125%;font-display:swap;src:url(/fuentes/archivo.woff2) format('woff2')}"
            ':root{--paper:#ECEFF7;--surface:#fff;--ink:#131A2E;--ink2:#414B66;--line:#CBD2E4;--accent:#2347E0;--sobre-accent:#fff;--link:#1F3FC9;--logo-verde:#00843D;color-scheme:light}'
            '@media (prefers-color-scheme:dark){:root{--paper:#0F1424;--surface:#181F34;--ink:#EEF1FA;--ink2:#B7BFD6;--line:#2B3552;--accent:#3D63FF;--link:#A3B6FF;--logo-verde:#2FA866;color-scheme:dark}}'
            'html{-webkit-text-size-adjust:100%;text-size-adjust:100%}@media screen and (max-width:640px){html{font-size:115%}}'
            'body{margin:0;background:var(--paper);color:var(--ink);font:1rem/1.55 Archivo,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;font-variant-numeric:tabular-nums}'
            'h1,h2{font-family:Archivo,system-ui,sans-serif;font-weight:700;font-stretch:108%}'
            'table{font-stretch:88%}'
            # La placa: el fondo blanco de la portada toma el color de la propulsión del auto.
            '.placa{display:block;border-radius:12px;isolation:isolate;line-height:0}figure .placa img{background:none;mix-blend-mode:multiply;border-radius:12px}'
            + ''.join(f'.p-{k}{{background:radial-gradient(ellipse 62% 60% at 50% 54%,rgb(255 255 255 / .62),rgb(255 255 255 / 0) 100%),{v}}}' for k, v in PLACAS.items()) + '@media print{.placa{background:none}}')
placa = lambda car: 'placa p-' + (car['type'] if car['type'] in PLACAS else 'ice')
# Esc cierra «Más» y devuelve el foco a su botón.
BARRA_JS = ('<script>document.addEventListener("keydown",function(e){if(e.key!=="Escape")return;'
            'document.querySelectorAll("details.barra-mas[open]").forEach(function(d){d.open=false;d.querySelector("summary").focus()})})</script>')

def barra(actual=''):
    """La barra de arriba de cada página generada. `actual` es el link de la página en la que se está."""
    l = lambda href, txt: f'<a href="{href}"' + (' aria-current="page"' if txt == actual else '') + f'>{txt}</a>'
    gral = (l('/?vista=concesionarios', 'Concesionarios') + l('/?vista=grupos', 'Grupos')
            + l('/novedades', 'Novedades') + l('/quien-hace-esto', 'Quién hace esto'))
    return ('<header class="barra"><div class="barra-in">'
            f'<a class="barra-marca" href="/" aria-label="Autograma, ir al inicio">{LOGO_BARRA}</a>'
            '<nav class="barra-vistas" aria-label="Vistas">' + l('/', 'Ayudame a elegir') + l('/?tabla', 'Tabla') + l('/?vista=ranking', 'Ranking') + '</nav>'
            '<nav class="barra-gral" aria-label="Más del sitio">' + gral + '</nav>'
            '<details class="barra-mas"><summary>Más</summary><nav aria-label="Más del sitio (menú)">' + gral + '</nav></details>'
            '</div></header>' + BARRA_JS)
FORM_SUGERENCIAS = 'https://docs.google.com/forms/d/e/1FAIpQLSdytJoPO5w4I-AjJiVyj_wwnPmWQFWs9k3sfjOMgyMXEkgKyQ/viewform'
DIR = os.path.join(RAIZ, 'autos')
DIR_VS = os.path.join(RAIZ, 'comparar')

TIPO = {'ev': '100% eléctrico', 'phev': 'híbrido enchufable', 'hev': 'híbrido', 'mhev': 'mild-hybrid',
        'ice': 'naftero o diésel', 'tbd': 'propulsión a confirmar'}
ESTADO = {'venta': 'A la venta', 'preventa': 'En preventa', 'nolanzado': 'Todavía no se lanzó en Argentina',
          'discontinuado': 'Ya no se vende'}
SENTINELA = {'YES': 'Sí', 'NO': 'No', 'OPT': 'Opcional', 'ND': 'Sin dato'}


def leer():
    s = open(os.path.join(RAIZ, 'index.html'), encoding='utf-8').read()
    a = s.index('const DATA = ['); data = json.loads(s[a + 13:s.find('];', a) + 1])
    cs = s.index('const CARS = ['); bloque = s[cs:s.index('];', cs)]
    cars = [dict(re.findall(r'(\w+):"([^"]*)"', o)) for o in re.findall(r'\{name:"[^}]*\}', bloque)]
    tags = re.findall(r'<img class="car-photo" data-slug="[^"]+"[^>]*>', s)
    slugs = [re.search(r'data-slug="([^"]+)"', t).group(1) for t in tags]
    creditos = [H.unescape((re.search(r'data-credito="([^"]*)"', t) or [None, ''])[1]) for t in tags]
    creditos = [cr if tiene_foto(re.search(r'data-slug="([^"]+)"', t)[1]) else SIN_FOTO for cr, t in zip(creditos, tags)]
    colores = json.loads(re.search(r'const COLORES_AR = (\{.*?\});\n', s).group(1))
    videos = json.loads(re.search(r'const VIDEOS = (\{.*?\});\n', s).group(1))
    extra = {k: json.loads(re.search(r'const ' + k + r' = (\{.*?\});\n', s).group(1))
             for k in ('SERVICE_MARCAS', 'SERVICE_OFICIAL', 'LLAMADOS', 'LLAMADOS_FUENTE')}
    assert len(cars) == len(slugs) == len(data[0][1][0]) - 1
    # Galería (2026-11-06, pedido de Mati): la página de cada auto muestra todas sus fotos, no solo la portada.
    global GALERIA
    GALERIA = {k: json.loads(re.search(r'const ' + k + r' = (\{.*?\});\n', s).group(1))
               for k in ('FOTOS_POR_AUTO', 'VISTAS_POR_FOTO', 'CREDITOS_POR_FOTO')}
    GALERIA['VISTA_NOMBRE'] = ast.literal_eval(re.search(r'const VISTA_NOMBRE = (\{.*?\});', s, re.S).group(1))
    return data, cars, slugs, creditos, colores, videos, extra


def celda(v):
    """(texto visible, aclaración o None) de una celda con la convención NR/NOTE/EXT/DET."""
    if v in SENTINELA: return SENTINELA[v], None
    m = re.match(r'^(NR|NOTE|EXT|DET):(.*?)(?:\|(.*))?$', v, re.S)
    if not m: return v, None
    pre, val, nota = m.groups()
    if pre == 'NR': return 'Sin dato', nota
    if pre == 'EXT': return val, ('No sale de la ficha oficial argentina. ' + (nota or '')).strip()
    return val, nota


def precio_usd(v):
    if not v.startswith('USD '): return None
    m = re.match(r'USD ([\d.]+)', v)
    return m.group(1).replace('.', '') if m else None


def fecha_corta(f):
    a, m, d = f.split('-'); return f'{int(d)}/{int(m)}/{a}'


def service_llamados_html(slug, extra):
    """Service oficial programado y llamados a revisión, lo mismo que la página del comparador."""
    e, out = H.escape, ''
    sv = extra['SERVICE_OFICIAL'].get(slug)
    if sv:
        m = extra['SERVICE_MARCAS'][sv['m']]
        pre = 'USD ' if m['mon'] == 'USD' else '$ '
        monto = lambda p: pre + f'{p:,}'.replace(',', '.') if isinstance(p, (int, float)) else e(str(p))
        total = sum(x[2] for x in sv['r'] if isinstance(x[2], (int, float)))
        filas = ''.join(f'<tr><th scope="row">{x[0]:,} km'.replace(',', '.') + (f' o {x[1]} meses' if x[1] else '') + f'</th><td>{monto(x[2])}</td></tr>' for x in sv['r'])
        nota = ' '.join(t for t in [f"Lo publica {m.get('pub') or sv['m']} en su sitio" + (f", {m['iva']}" if m.get('iva') else '') + '.', m.get('alc'), m.get('v'), sv.get('n'),
                                    f"Consultado el {fecha_corta(m['c'])}."] if t)
        out += (f'<section><h2>Service oficial programado</h2><table>{filas}<tr><th scope="row">Los {len(sv["r"])} suman</th><td>{monto(total)}</td></tr></table>'
                f'<p class="nota">{e(nota)} <a href="{e(m["f"][0])}" rel="nofollow">Fuente</a>.</p></section>')
    ll, f = extra['LLAMADOS'].get(slug, []), extra['LLAMADOS_FUENTE']
    fuente = f'<a href="{e(f["u"])}" rel="nofollow">registro oficial de alertas de productos</a>, consultado el {fecha_corta(f["c"])}'
    out += ('<section><h2>Llamados a revisión</h2>' + (
        '<ul class="vs">' + ''.join(f'<li><b>{fecha_corta(x["f"])}{" (fecha por confirmar)" if x.get("dud") else ""}, {e(x["mod"])}:</b> {e(x["d"])}</li>' for x in ll) + f'</ul><p class="nota">Cada llamado alcanza solo a unidades de ciertos lotes o años: el registro no siempre aclara cuáles. Del {fuente}.</p>'
        if ll else f'<p class="nota">No figura ninguno en el {fuente}.</p>') + '</section>')
    return out


GALERIA = {}


# Las cinco placas de la portada (2027-01-01): la clave de colores del sitio, con el auto de la tabla más patentado de 2026 en cada
# propulsión. Sale de la fila Patentamientos 2026: es un dato, no una recomendación.
PLACA_TXT = [('ice', 'Nafta o diésel', 'ice', '0 0 12 16'), ('mhev', 'Mild-hybrid', 'hev', '0 0 21 16'), ('hev', 'Híbrido', 'hev', '0 0 21 16'),
             ('phev', 'Enchufable', 'phev', '0 0 22 16'), ('ev', 'Eléctrico', 'ev', '0 0 11 16')]
def placas_html(data, cars, slugs):
    fila = next(r for c in data for r in c[1] if r[0] == 'Patentamientos 2026 (unidades)')
    lis = []
    for tipo, nombre, icono, caja in PLACA_TXT:
        cand = [(numero(celda(fila[i + 1])[0]) or 0, -i) for i, c in enumerate(cars) if c['type'] == tipo]
        n, i = max(cand, default=(0, 0)); i = -i
        if not n: continue
        sl = slugs[i]
        lis.append(f'<li><a href="/?auto={sl}" data-p="{tipo}" data-placa="{sl}"><b><svg class="prop-icon" viewBox="{caja}" aria-hidden="true"><use href="#p-{icono}"/></svg>{nombre}</b>'
                   f'<span class="placa-foto"><img src="fotos/med/{sl}.jpg{fv(sl)}" alt="" width="480" height="304"></span><small>{H.escape(cars[i]["name"])}</small></a></li>')
    return ('<nav class="placas" aria-label="Qué dice cada color"><p>El color de fondo de cada auto dice cómo se mueve. Estos son los más patentados de 2026 de cada tipo.</p><ul>'
            + ''.join(lis) + '</ul></nav>')


def galeria_html(slug, nombre):
    """Las fotos 2 en adelante de un auto (la 1 es la portada, que va arriba), cada una con su vista y su crédito."""
    n = GALERIA.get('FOTOS_POR_AUTO', {}).get(slug, 0)
    if n < 2 or not tiene_foto(slug): return ''
    vistas = GALERIA['VISTAS_POR_FOTO'].get(slug, [])
    creditos = GALERIA['CREDITOS_POR_FOTO'].get(slug, [])
    e = H.escape
    figs = []
    for k in range(1, n):
        if not os.path.exists(os.path.join(RAIZ, 'fotos', f'{slug}-{k + 1}.jpg')): continue
        vista = GALERIA['VISTA_NOMBRE'].get(vistas[k], vistas[k]) if k < len(vistas) else ''
        cred = creditos[k] if k < len(creditos) else ''
        pie = ' · '.join(p for p in (vista, cred) if p)
        figs.append(f'<figure><img src="/fotos/{slug}-{k + 1}.jpg{fv(slug)}" alt="{e(nombre)}{(": " + e(vista)) if vista else ""}" '
                    f'loading="lazy">{f"<figcaption>{e(pie)}</figcaption>" if pie else ""}</figure>')
    return f'<section class="galeria"><h2>Más fotos</h2>{"".join(figs)}</section>' if figs else ''


def versiones_html(lista):
    """Las versiones de un modelo con su precio; las que tienen página llevan link, la que se está mirando va marcada."""
    if not lista: return ''
    e = H.escape
    filas = ''.join('<tr><th scope="row">' + (f'<b>{e(n)}</b> <small>esta página</small>' if actual else f'<a href="{e(href)}">{e(n)}</a>' if href else e(n)) +
                    (' <small>la de la tabla</small>' if ref else '') + f'</th><td>{e(precio)}</td></tr>' for n, precio, href, actual, ref in lista)
    return (f'<section><h2>Versiones ({len(lista)})</h2><table>{filas}</table><p class="nota">Las versiones de su misma propulsión, con el '
            'precio de lista que publica la marca. Las que no tienen link todavía no tienen su equipamiento cargado.</p></section>')


def pagina(i, data, car, slug, credito, colores, videos, vs=(), extra=None, ver=None, versiones=()):
    """La página de un modelo o, con `ver` ({slug, nombre, intro, sufijo}), la de una de sus versiones: `data` ya trae sus celdas."""
    nombre = ver['nombre'] if ver else car['name']
    pslug = ver['slug'] if ver else slug
    filas = {f[0]: f[i + 1] for cat in data for f in cat[1]}
    precio, _ = celda(filas['Precio de lista (versión más completa de la tabla)'])
    largo, _ = celda(filas['Longitud (mm)'])
    tipo = TIPO.get(car['type'], '')
    desc_partes = [f'{nombre}: {tipo}', car.get('body', ''), ESTADO.get(car['status'], '')]
    if precio != 'Sin dato': desc_partes.append(f'precio {precio}')
    desc = ', '.join(p for p in desc_partes if p) + '. Ficha técnica oficial, equipamiento, colores y comparación con otros autos 0 km en Argentina.'
    if ver: desc = f'{nombre}, versión del {car["name"]}' + (f', precio {precio}' if precio != 'Sin dato' else '') + '. ' + ver['intro'] + ' Ficha técnica y equipamiento en Argentina.'
    titulo = f'{nombre}: precio, ficha técnica y equipamiento en Argentina'
    url = f'{SITIO}/autos/{pslug}'
    foto = f'{SITIO}/fotos/{slug}-1.jpg{fv(slug)}' if tiene_foto(slug) else f'{SITIO}/og.jpg'
    e = H.escape
    # Ficha completa, por categoría
    secciones = []
    for cat, fs in data:
        trs = []
        for f in fs:
            txt, nota = celda(f[i + 1])
            trs.append(f'<tr><th scope="row">{e(f[0])}</th><td>{e(txt)}' + (f'<small>{e(nota)}</small>' if nota else '') + '</td></tr>')
        secciones.append(f'<section><h2>{e(cat)}</h2><table>{"".join(trs)}</table></section>')
    col = colores.get(slug) or {}
    colores_html = ''
    if col.get('c'):
        colores_html = ('<section><h2>Colores en Argentina</h2><ul class="colores">' + ''.join('<li>' + (f'<span class="muestra" style="background:{m[0]}" title="Muestra del color tomada de {e(m[1])}"></span>' if m else '') + f'{e(c)}</li>'
                                  for c, m in zip(col['c'], col.get('m') or [None] * len(col['c']))) +
                        f'</ul><p class="nota">{e(col.get("n", ""))} Fuente: <a href="{e(col["f"])}" rel="nofollow">{e(col.get("d", "oficial"))}</a>.</p></section>')
    videos_html = ''
    if videos.get(slug):
        fecha = lambda f: '/'.join(str(int(x)) for x in list(reversed(f.split('-')))[:2]) + '/' + f[:4]
        tipo_txt = {'prueba': 'Prueba', 'adelanto': 'Adelanto, sin prueba a fondo', 'presentación': 'Presentación, sin manejo',
                    'informe': 'Informe con varios autos', 'otra versión': 'Contacto con otra versión'}
        orden = sorted(videos[slug], key=lambda v: (v.get('tipo', 'prueba') != 'prueba', [-ord(c) for c in v['f']]))
        videos_html = ('<section><h2>Reseñas en video</h2><ul class="videos">' +
                       ''.join(f'<li><a href="https://www.youtube.com/watch?v={e(v["id"])}" rel="nofollow">{e(v["t"])}</a> '
                               f'<small>{e(tipo_txt[v.get("tipo", "prueba")])}. {e(v["canal"])}, {fecha(v["f"])}, {v["s"] // 60}:{v["s"] % 60:02d} min'
                               f'{". " + e(v["n"]) if v.get("n") else ""}</small></li>' for v in orden) +
                       '</ul><p class="nota">Videos de periodistas: las pruebas son del mismo modelo y versión; lo demás va marcado. Son opiniones de terceros, no datos de la ficha.</p></section>')
    ld = {'@context': 'https://schema.org', '@type': 'Car', 'name': nombre, 'url': url, 'image': foto,
          'brand': {'@type': 'Brand', 'name': car['brand']}, 'bodyType': car.get('body', ''),
          'vehicleConfiguration': tipo}
    if ver: colores, videos, extra = {}, {}, None
    usd = precio_usd(filas['Precio de lista (versión más completa de la tabla)'])
    if usd and car['status'] == 'venta':
        ld['offers'] = {'@type': 'Offer', 'price': usd, 'priceCurrency': 'USD', 'availability': 'https://schema.org/InStock'}
    return f'''<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="icon" href="/marca/icono-oscuro.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="/apple-touch-icon.png"><link rel="manifest" href="/manifest.webmanifest"><meta name="apple-mobile-web-app-title" content="Autograma">
<title>{e(titulo)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="article"><meta property="og:title" content="{e(titulo)}">
<meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{url}">
<meta property="og:image" content="{foto}"><meta property="og:image:width" content="{900 if tiene_foto(slug) else 1200}"><meta property="og:image:height" content="{570 if tiene_foto(slug) else 630}">
<meta name="twitter:card" content="summary_large_image">
{'' if ver else f'<link rel="alternate" type="application/rss+xml" title="{e(nombre)}: cambios de precio y promociones" href="/autos/{slug}.xml">'}
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
<style>
{BASE_CSS}
main{{max-width:880px;margin:0 auto;padding:16px}}
a{{color:var(--link)}} h1{{font-size:clamp(1.5rem,5vw,2.1rem);line-height:1.1;margin:8px 0 4px;text-wrap:balance}}
.sub{{color:var(--ink2);margin:0 0 12px}} figure{{margin:0}} figure img{{width:100%;height:auto;background:#fff;border-radius:12px}}
figcaption{{font-size:.75rem;color:var(--ink2)}} .galeria{{display:grid;gap:14px;margin:18px 0}} .galeria h2{{margin:0}} .cta{{display:inline-block;margin:12px 0;padding:11px 18px;border-radius:8px;background:var(--accent);color:var(--sobre-accent);text-decoration:none;font-weight:600}}
h2{{font-size:1.15rem;margin:24px 0 6px;border-bottom:1px solid var(--line);padding-bottom:5px}} table{{width:100%;table-layout:fixed;border-collapse:collapse;font-variant-numeric:tabular-nums}}
th,td{{text-align:left;vertical-align:top;padding:5px 6px;border-bottom:1px solid var(--line);overflow-wrap:anywhere}} th{{font-weight:500;width:42%;color:var(--ink2)}}
td small{{display:block;font-size:.75rem;color:var(--ink2)}} .colores{{list-style:none;padding:0;display:flex;flex-wrap:wrap;gap:6px}}
.colores li{{border:1px solid var(--line);border-radius:6px;padding:3px 9px}}
.muestra{{display:inline-block;width:.9em;height:.9em;border-radius:50%;border:1px solid var(--line);vertical-align:-.1em;margin-right:5px}}
.vs{{padding-left:18px}} .vs li{{margin:3px 0}} .videos{{padding-left:18px}} .videos li{{margin:4px 0}} .videos small{{display:block;color:var(--ink2)}} .nota,footer{{font-size:.8rem;color:var(--ink2)}}
{BARRA_CSS}
</style>{CLARITY}</head>
<body>{barra()}<main>
<p class="sub"><a href="/">Inicio</a> / {e(car['brand'])}{f' / <a href="/autos/{slug}">{e(car["name"])}</a>' if ver else ''}</p>
<h1>{e(nombre)}</h1>
<p class="sub">{e(tipo.capitalize())}, {e(car.get('body', ''))}. {e(ESTADO.get(car['status'], ''))}. Precio de lista: {e(precio)}.</p>
{f'<p>{e(ver["intro"])}</p>' if ver else ''}<figure><span class="{placa(car)}"><img src="{img_auto(slug)}" alt="{e(car['name'] if ver else nombre)}" width="900" height="570"></span>{f'<figcaption>{e(("Las fotos son de la " + car["name"] + ", la versión de la tabla. " if ver else "") + credito)}</figcaption>' if credito else ''}</figure>
<a class="cta" href="{f'/?autos={slug}~{ver["sufijo"]}' if ver else f'/?auto={slug}'}">Compararlo con otros autos</a>
{galeria_html(slug, car["name"])}
{f'<p class="nota">Los colores, el service oficial, los llamados a revisión, las reseñas en video y las comparaciones están en <a href="/autos/{slug}">la página del {e(car["name"])}</a>.</p>' if ver else f'<p class="nota">Para enterarte cuando cambie su precio o salga una promoción, sumá <a href="/autos/{slug}.xml">su RSS</a> a tu lector de noticias.</p>'}
{versiones_html(versiones)}
{vs_html(vs)}
{service_llamados_html(slug, extra) if extra else ''}
{colores_html}
{videos_html}
{''.join(secciones)}
<footer><p>Datos de la ficha técnica oficial argentina; lo que sale de otra fuente está aclarado. "Sin dato" quiere decir que la fuente no lo informa, no que el auto no lo tenga.</p>
<p>¿Un dato mal o una idea? <a href="{FORM_SUGERENCIAS}?usp=pp_url&amp;entry.1360569446={quote(nombre)}" rel="nofollow">Sugerencias</a>.</p>
<p><a href="/">Volver al comparativo</a>. <a href="/quien-hace-esto">Quién hace esto</a>.</p></footer>
</main></body></html>
'''


MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']
fecha_larga = lambda f: f'{int(f[8:])} de {MESES[int(f[5:7]) - 1]} de {f[:4]}'
usd = lambda n: 'USD ' + f'{n:,}'.replace(',', '.')
# Un cambio de precio de menos del 1% no se informa nunca, ni como baja ni como suba (pedido del
# usuario, 2026-10-18: «Bajó el CS55 Plus: USD 32.000 → USD 31.990» no es una novedad). Vale para
# Novedades, el RSS de cada auto (cambios de lista y promos con precio) y, en index.html, para
# Seguir un auto, el historial del precio, las rebajas y Dónde comprarlo (cambioChico).
CAMBIO_MIN = 0.01
cambio_chico = lambda antes, ahora: abs(ahora - antes) < CAMBIO_MIN * antes


def novedades(cars, slugs):
    """Novedades (2026-10-08): salen de datos que ya existen, nunca escritas a mano salvo
    novedades.json (hitos del sitio). Cambios de precio de HISTORIAL_PRECIOS (misma versión),
    promos vigentes de cada marca (concesionarios.json) y novedades.json."""
    s = open(os.path.join(RAIZ, 'index.html'), encoding='utf-8').read()
    hist = json.loads(re.search(r'const HISTORIAL_PRECIOS = (\{.*?\});\n', s).group(1))
    nombre = dict(zip(slugs, (c['name'] for c in cars)))
    items = []
    for sl, h in hist.items():
        for a, b in zip(h, h[1:]):
            if a[2] != b[2] or cambio_chico(a[1], b[1]): continue
            d = b[1] - a[1]
            items.append({'fecha': b[0], 'titulo': f"{'Bajó' if d < 0 else 'Subió'} el {nombre.get(sl, sl)}: {usd(a[1])} → {usd(b[1])}",
                          'texto': f"Precio de lista oficial de la versión {b[2]}, {'menos' if d < 0 else 'más'} {usd(abs(d))} que en la lista anterior.",
                          'link': f'/autos/{sl}'})
    hoy = date.today().isoformat()
    red = json.load(open(os.path.join(RAIZ, 'concesionarios.json'), encoding='utf-8'))
    por_slug = {sl: i for i, sl in enumerate(slugs)}
    for marca, m in sorted(red['marcas'].items()):
        ps = [p for p in m.get('promos', []) if p['tipo'] != 'precio' and (not p.get('vigencia') or p['vigencia'] >= hoy)]
        if not ps: continue
        autos = sorted({nombre[a] for p in ps for a in p['autos'] if a in por_slug}) or ['toda la gama']
        items.append({'fecha': m.get('promos_consultado', hoy), 'titulo': f'Promociones de {marca}: {len(ps)} vigente' + ('s' if len(ps) > 1 else ''),
                      'texto': 'Para ' + ', '.join(autos[:6]) + (' y más' if len(autos) > 6 else '') + '. ' + ' '.join(p['texto'] for p in ps[:2])[:300],
                      'link': next((f'/autos/{a}' for p in ps for a in p['autos'] if a in por_slug), '/')})
    items += json.load(open(os.path.join(RAIZ, 'novedades.json'), encoding='utf-8'))
    items.sort(key=lambda x: x['fecha'], reverse=True)
    e = H.escape
    pagina_html = f'''<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="icon" href="/marca/icono-oscuro.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="/apple-touch-icon.png"><link rel="manifest" href="/manifest.webmanifest"><meta name="apple-mobile-web-app-title" content="Autograma">
<title>Novedades de Autograma: precios, promociones y autos nuevos</title>
<meta name="description" content="Bajas y subas de precio de lista, promociones vigentes de cada marca y autos nuevos en Autograma, el comparativo de autos 0 km en Argentina.">
<link rel="canonical" href="{SITIO}/novedades">
<link rel="alternate" type="application/rss+xml" title="Novedades" href="/novedades.xml">
<style>
{BASE_CSS}
main{{max-width:760px;margin:0 auto;padding:16px}} a{{color:var(--link)}} h1{{font-size:clamp(1.5rem,5vw,2.1rem);line-height:1.1;margin:8px 0;text-wrap:balance}}
.sub{{color:var(--ink2);margin:0 0 16px}} ol{{list-style:none;margin:0;padding:0}}
li{{border-bottom:1px solid var(--line);padding:10px 0}} time{{font-size:.8rem;color:var(--ink2)}}
h2{{font-size:1.05rem;margin:2px 0}} p{{margin:2px 0}}
{BARRA_CSS}
</style>{CLARITY}</head><body>{barra('Novedades')}<main>
<p class="sub"><a href="/">Inicio</a> / Novedades</p>
<h1>Novedades</h1>
<p class="sub">Cambios de precio de lista, promociones vigentes y lo nuevo del comparativo. También por <a href="/novedades.xml">RSS</a>.</p>
<ol>{''.join(f'<li><time datetime="{x["fecha"]}">{fecha_larga(x["fecha"])}</time><h2><a href="{e(x["link"])}">{e(x["titulo"])}</a></h2><p>{e(x["texto"])}</p></li>' for x in items)}</ol>
</main></body></html>
'''
    rfc = lambda f: datetime(int(f[:4]), int(f[5:7]), int(f[8:]), 12, tzinfo=timezone.utc).strftime('%a, %d %b %Y %H:%M:%S +0000')
    rss = ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel>\n'
           f'<title>Autograma: novedades</title><link>{SITIO}/novedades</link>'
           '<description>Cambios de precio de lista, promociones vigentes y autos nuevos.</description><language>es-ar</language>\n' +
           ''.join(f'<item><title>{e(x["titulo"])}</title><link>{SITIO}{e(x["link"])}</link>'
                   f'<guid isPermaLink="false">{e(x["fecha"] + " " + x["titulo"])}</guid><pubDate>{rfc(x["fecha"])}</pubDate>'
                   f'<description>{e(x["texto"])}</description></item>\n' for x in items[:60]) +
           '</channel></rss>\n')
    return pagina_html, rss


def vs_html(vs):
    if not vs: return ''
    return ('<section><h2>Comparaciones</h2><ul class="vs">' +
            ''.join(f'<li><a href="/comparar/{u}">{H.escape(t)}</a></li>' for u, t in vs) + '</ul></section>')


def promos_de(slug, marca, red, hoy):
    """Promos vigentes que nombran a este auto (o a toda la gama): las de la marca y las de cada local."""
    vale = lambda p: (slug in p['autos'] or '*' in p['autos']) and (not p.get('vigencia') or p['vigencia'] >= hoy)
    m = red['marcas'].get(marca, {})
    out = [(f'Promoción de {marca}', p, p.get('consultado') or m.get('promos_consultado')) for p in m.get('promos', []) if vale(p)]
    out += [(f'Oferta de {c["nombre"]}', p, p.get('consultado')) for c in red.get('concesionarios', [])
            if marca in c.get('marcas', []) for p in c.get('promos', []) if vale(p)]
    return [(t, p, f) for t, p, f in out if f]


def rss_auto(car, slug, hist, red, hoy, lista=None):
    """RSS de un auto (2026-10-11, "Seguir un auto"): sus cambios de precio de lista (misma versión) y
    las promociones vigentes que lo nombran. Sin cuentas ni mails: el que quiere enterarse sin entrar
    al sitio lo suma a su lector. Sale solo de datos que ya están; un auto sin novedades da un RSS vacío."""
    nombre, e, items = car['name'], H.escape, []
    h = hist.get(slug, [])
    for a, b in zip(h, h[1:]):
        if a[2] != b[2] or cambio_chico(a[1], b[1]): continue
        d = b[1] - a[1]
        items.append({'fecha': b[0], 'titulo': f"{'Bajó' if d < 0 else 'Subió'} el {nombre}: {usd(a[1])} → {usd(b[1])}",
                      'texto': f"Precio de lista oficial de la versión {b[2]}."})
    for t, p, f in promos_de(slug, car['brand'], red, hoy):
        pr = p.get('precio')
        if lista and pr and pr.get('moneda') == 'USD' and cambio_chico(lista, pr['monto']): continue   # a menos del 1% de la lista
        items.append({'fecha': f, 'titulo': f'{t} para el {nombre}', 'texto': p['texto'][:400]})
    items.sort(key=lambda x: (x['fecha'], x['titulo']), reverse=True)
    rfc = lambda f: datetime(int(f[:4]), int(f[5:7]), int(f[8:]), 12, tzinfo=timezone.utc).strftime('%a, %d %b %Y %H:%M:%S +0000')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel>\n'
            f'<title>{e(nombre)}: precio y promociones</title><link>{SITIO}/autos/{slug}</link>'
            f'<description>Cambios del precio de lista del {e(nombre)} y promociones vigentes de la marca y sus concesionarios.</description><language>es-ar</language>\n' +
            ''.join(f'<item><title>{e(x["titulo"])}</title><link>{SITIO}/autos/{slug}</link>'
                    f'<guid isPermaLink="false">{e(slug + " " + x["fecha"] + " " + x["titulo"])}</guid><pubDate>{rfc(x["fecha"])}</pubDate>'
                    f'<description>{e(x["texto"])}</description></item>\n' for x in items) +
            '</channel></rss>\n')


# Comparaciones "X vs Y" (2026-10-11): Google recibe muchas búsquedas "A vs B" y el comparador
# interactivo no se indexa. Cada auto a la venta (o en preventa) con precio en dólares se compara con
# sus 2 rivales más cercanos: misma carrocería (SUV y crossover juntos; los 4x4 con reductora, entre
# ellos), y la menor suma de diferencia
# de largo (cada 250 mm cuenta 1), de precio (cada 15% cuenta 1) y de propulsión (0,75 si no es la
# misma familia). Un rival a más de 45 cm de largo o 35% de precio no cuenta: mejor sin par que un par
# forzado. Las páginas no agregan datos: ordenan los de la ficha de cada uno.
FAMILIA = {'ev': 'ev', 'phev': 'phev', 'hev': 'hev', 'mhev': 'hev', 'ice': 'ice', 'tbd': 'tbd'}
GRUPO = {'SUV': 'suv', 'Crossover': 'suv'}


def numero(txt):
    m = re.match(r'(?:USD )?([\d.]+)', txt or '')
    return float(m.group(1).replace('.', '')) if m else None


def rivales(data, cars, slugs):
    filas = {f[0]: f for cat in data for f in cat[1]}
    # Todoterreno = SUV o crossover 4x4 con reductora, según la fila Tracción (como TODOTERRENO del script).
    todoterreno = {slugs[i] for i, c in enumerate(cars) if c.get('body') in ('SUV', 'Crossover')
                   and celda(filas['Tracción'][i + 1])[0] == '4x4 con reductora'}
    datos = []
    for i, c in enumerate(cars):
        if c['status'] not in ('venta', 'preventa'): continue
        pr = celda(filas['Precio de lista (versión más completa de la tabla)'][i + 1])[0]
        largo = numero(celda(filas['Longitud (mm)'][i + 1])[0])
        if not pr.startswith('USD ') or not largo: continue
        grupo = 'todoterreno' if slugs[i] in todoterreno else GRUPO.get(c.get('body'), c.get('body'))
        datos.append((i, numero(pr), largo, grupo, FAMILIA.get(c['type'])))
    pares = set()
    for i, p, l, g, f in datos:
        cerca = sorted(((abs(l - l2) / 250 + abs(p - p2) / (0.15 * (p + p2) / 2) + (0 if f == f2 else .75), slugs[j], j)
                        for j, p2, l2, g2, f2 in datos if j != i and g2 == g and abs(l - l2) <= 450 and max(p, p2) <= 1.35 * min(p, p2)))
        for _, _, j in cerca[:2]:
            pares.add(tuple(sorted((i, j), key=lambda k: slugs[k])))
    return sorted(pares, key=lambda ab: (slugs[ab[0]], slugs[ab[1]]))


def pagina_vs(a, b, data, cars, slugs, creditos):
    e = H.escape
    A, B = cars[a], cars[b]
    url = f'{SITIO}/comparar/{slugs[a]}-vs-{slugs[b]}'
    titulo = f"{A['name']} vs {B['name']}: precio, medidas y equipamiento"
    desc = (f"Comparación del {A['name']} y el {B['name']} en Argentina: precio de lista, propulsión, potencia, "
            'autonomía, baúl, seguridad y equipamiento, según sus fichas oficiales.')
    difs, iguales = [], 0
    for cat, fs in data:
        trs = []
        for f in fs:
            (ta, na), (tb, nb) = celda(f[a + 1]), celda(f[b + 1])
            if ta == tb: iguales += 1; continue
            td = lambda t, n: f'<td>{e(t)}' + (f'<small>{e(n)}</small>' if n else '') + '</td>'
            trs.append(f'<tr><th scope="row">{e(f[0])}</th>{td(ta, na)}{td(tb, nb)}</tr>')
        if trs: difs.append(f'<tr class="cat"><th colspan="3" scope="colgroup">{e(cat)}</th></tr>' + ''.join(trs))
    fig = lambda k: (f'<figure><span class="{placa(cars[k])}"><img src="{img_auto(slugs[k])}" alt="{e(cars[k]["name"])}" width="900" height="570"></span>'
                     f'<figcaption><b>{e(cars[k]["name"])}</b>' + (f'<br>{e(creditos[k])}' if creditos[k] else '') + '</figcaption></figure>')
    return f'''<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="icon" href="/marca/icono-oscuro.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="/apple-touch-icon.png"><link rel="manifest" href="/manifest.webmanifest"><meta name="apple-mobile-web-app-title" content="Autograma">
<title>{e(titulo)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="article"><meta property="og:title" content="{e(titulo)}">
<meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{url}">
<meta property="og:image" content="{SITIO}{img_auto(slugs[a]) if tiene_foto(slugs[a]) else '/og.jpg'}">
<style>
{BASE_CSS}
main{{max-width:880px;margin:0 auto;padding:16px}}
a{{color:var(--link)}} h1{{font-size:clamp(1.5rem,5vw,2.1rem);line-height:1.1;margin:8px 0 4px;text-wrap:balance}}
.sub{{color:var(--ink2);margin:0 0 12px}} .fotos{{display:grid;grid-template-columns:1fr 1fr;gap:10px}} figure{{margin:0}}
figure img{{width:100%;height:auto;background:#fff;border-radius:12px}} figcaption{{font-size:.75rem;color:var(--ink2)}} figcaption b{{color:var(--ink);font-size:.9rem}}
.cta{{display:inline-block;margin:12px 0;padding:11px 18px;border-radius:8px;background:var(--accent);color:var(--sobre-accent);text-decoration:none;font-weight:600}}
h2{{font-size:1.15rem;margin:24px 0 6px;border-bottom:1px solid var(--line);padding-bottom:5px}} table{{width:100%;table-layout:fixed;border-collapse:collapse;font-variant-numeric:tabular-nums}}
th,td{{text-align:left;vertical-align:top;padding:5px 6px;border-bottom:1px solid var(--line);overflow-wrap:anywhere}} th{{font-weight:500;width:34%;color:var(--ink2)}}
thead th{{color:var(--ink);font-weight:700}} tr.cat th{{color:var(--ink);font-weight:700;padding-top:14px}}
td small{{display:block;font-size:.75rem;color:var(--ink2)}} .nota,footer{{font-size:.8rem;color:var(--ink2)}}
{BARRA_CSS}
</style>{CLARITY}</head>
<body>{barra()}<main>
<p class="sub"><a href="/">Inicio</a> / Comparaciones</p>
<h1>{e(A['name'])} vs {e(B['name'])}</h1>
<p class="sub">Dos autos parecidos en carrocería, tamaño y precio, con los datos de sus fichas oficiales.</p>
<div class="fotos">{fig(a)}{fig(b)}</div>
<a class="cta" href="/?autos={slugs[a]},{slugs[b]}">Compararlos en la tabla interactiva</a>
<h2>En qué se diferencian</h2>
<table><thead><tr><th scope="col">Dato</th><th scope="col">{e(A['name'])}</th><th scope="col">{e(B['name'])}</th></tr></thead><tbody>{''.join(difs)}</tbody></table>
<p class="nota">En los otros {iguales} datos de la ficha dicen lo mismo. "Sin dato" quiere decir que la fuente no lo informa, no que el auto no lo tenga.</p>
<p>La página de cada uno: <a href="/autos/{slugs[a]}">{e(A['name'])}</a> y <a href="/autos/{slugs[b]}">{e(B['name'])}</a>.</p>
<footer><p>Datos de la ficha técnica oficial argentina; lo que sale de otra fuente está aclarado.</p>
<p><a href="/">Volver al comparativo</a>. <a href="/quien-hace-esto">Quién hace esto</a>.</p></footer>
</main></body></html>
'''


def quien():
    """Quién hace esto (2026-10-11): quién está detrás, su relación con las marcas (ninguna) y cómo se
    arman los datos. En primera persona, como lo contó el dueño del sitio. Solo afirma lo que es cierto
    del sitio: si se suma publicidad u otra medición de visitas además de Clarity, hay que cambiar "Privacidad"."""
    return f'''<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="icon" href="/marca/icono-oscuro.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="/apple-touch-icon.png"><link rel="manifest" href="/manifest.webmanifest"><meta name="apple-mobile-web-app-title" content="Autograma">
<title>Quién hace Autograma</title>
<meta name="description" content="Un comparativo hecho por un particular, sin relación comercial con marcas ni concesionarios: por qué existe y cómo se arman los datos.">
<link rel="canonical" href="{SITIO}/quien-hace-esto">
<style>
{BASE_CSS}
main{{max-width:680px;margin:0 auto;padding:16px}} a{{color:var(--link)}} h1{{font-size:clamp(1.5rem,5vw,2.1rem);line-height:1.1;margin:8px 0 12px;text-wrap:balance}}
h2{{font-size:1.15rem;margin:24px 0 6px;border-bottom:1px solid var(--line);padding-bottom:5px}} .sub{{color:var(--ink2);margin:0 0 12px}} ul{{padding-left:20px}} li{{margin:4px 0}}
{BARRA_CSS}
</style>{CLARITY}</head><body>{barra('Quién hace esto')}<main>
<p class="sub"><a href="/">Inicio</a> / Quién hace esto</p>
<h1>Quién hace esto</h1>
<p>Hago este comparativo por mi cuenta. <b>No tengo ninguna relación comercial</b> con marcas, importadores ni concesionarios: nadie paga por aparecer ni por cómo aparece, y el sitio no tiene publicidad.</p>
<h2>Por qué</h2>
<p>Tengo un BYD Song Pro GS. Después de usarlo descubrí cuánto auto dan los chinos por lo que cuestan, y sentí la necesidad de ayudar a difundirlo para que otros los evalúen con datos antes de comprar.</p>
<p>Lo cuento también para que lo tengas en cuenta: el Song Pro está en la tabla con las mismas reglas que todos.</p>
<h2>Cómo se arman los datos</h2>
<ul>
<li>Salen de la ficha técnica oficial argentina de cada auto. Lo que viene de otro mercado o de la prensa está marcado, con su fuente.</li>
<li>Si la ficha no informa algo, dice «s/d»: nunca se completa a ojo ni por parecido con otro auto.</li>
<li>Los precios son los de la lista oficial de cada marca, con su fecha; si una marca no la publica, se aclara de dónde sale. Las promociones, solo del sitio de la marca o del concesionario.</li>
<li>Cada semana se revisan las fichas, los precios y las promociones.</li>
</ul>
<h2>Privacidad</h2>
<p>El sitio no tiene publicidad y no pide registrarte. Para entender cómo se usa y mejorarlo, mide las visitas con <a href="https://clarity.microsoft.com" rel="nofollow">Microsoft Clarity</a>: registra de forma anónima los clics, el scroll y las páginas que recorrés, y para eso guarda cookies propias. Lo que guardás (los autos que seguís, tu provincia, tu cochera) queda en tu navegador.</p>
<h2>Sugerencias</h2>
<p>Un dato que está mal, un auto que falta o una idea para el sitio: contame en <a href="{FORM_SUGERENCIAS}" rel="nofollow">este formulario</a> (es de Google; lo que escribís lo veo solo yo). Si es un dato, pasá el link de la ficha o la página oficial que lo dice: cada dato del sitio tiene que tener su fuente.</p>
<p><a href="/">Volver al comparativo</a></p>
</main></body></html>
'''


def red_oficial():
    d = json.load(open(os.path.join(RAIZ, 'concesionarios.json'), encoding='utf-8'))
    red = {}
    for c in d.get('concesionarios', []):
        serv = set(c.get('servicios') or [])
        for m in c.get('marcas', []):
            r = red.setdefault(m, {'puntos': 0, 'talleres': 0, 'distingue': False, 'prov': {}})
            pr = r['prov'].setdefault(c.get('provincia') or 's/d', {'puntos': 0, 'talleres': 0})
            r['puntos'] += 1; pr['puntos'] += 1
            if 'posventa' in serv:
                r['talleres'] += 1; pr['talleres'] += 1; r['distingue'] = True
    for m, r in red.items():
        if not r['distingue']:
            r['talleres'] = None
            for pr in r['prov'].values(): pr['talleres'] = None
        del r['distingue']
    return {'fecha': d.get('fecha'), 'marcas': red}


def cv_desde_kw(k):
    """La celda de CV de una versión, desde la de kW: lo mismo que cvDesdeKw de index.html."""
    if k.startswith('NR:') or k == 'ND': return k
    m0 = re.match(r'^(NOTE|EXT|DET):', k); pre = m0.group(1) if m0 else 'DET'
    vis, *exp = re.sub(r'^(NOTE|EXT|DET):', '', k).split('|')
    m = re.match(r'^(\d[\d.,]*)(.*)$', vis)
    if not m: return 'NR:s/d|La potencia en kW de esta versión no es una cifra.'
    n = float(m.group(1).replace('.', '').replace(',', '.'))
    cv = f'{int(n / 0.73549875 + 0.5):,}'.replace(',', '.')
    return pre + ':' + cv + m.group(2) + '|' + ' '.join(['Calculado desde los ' + m.group(1) + ' kW de la ficha (1 CV = 0,7355 kW).'] + (['|'.join(exp)] if exp else []))


def sufijo_version(slug, v):
    m, p = slug.split('-'), v.split('-'); k = 0
    while k < len(m) and k < len(p) - 1 and m[k] == p[k]: k += 1
    return '-'.join(p[k:])


def paginas_de_versiones(i, data, car, slug, cred, vers, vj):
    """(lista de versiones para la página del modelo, [(slug, html)] de cada versión con equipamiento que no es la de la tabla).
    Una versión con solo el precio («pend») no tiene página: sería la del modelo con otro precio."""
    if len(vers) < 2: return (), []
    def usd_de(x):
        n = numero(celda(x['p'])[0].replace('$ ', '')); return (n is None, n or 0)
    orden = sorted(vers, key=usd_de)
    con_pag = {x['v'] for x in vers if not x.get('ref') and not x.get('pend') and x['v'] in vj['versiones']}
    ref = next(x for x in vers if x.get('ref'))
    lista = lambda actual: [(x['n'], celda(x['p'])[0], f'/autos/{slug}' if x.get('ref') else f'/autos/{x["v"]}' if x['v'] in con_pag else None,
                             x['v'] == actual, bool(x.get('ref'))) for x in orden]
    filas_ref = {f[0]: f[i + 1] for cat in data for f in cat[1]}
    tilde = lambda c: c == 'YES' or (not c.startswith('NR:') and re.match(r'^Sí(?!\w)', celda(c)[0]) is not None)
    no = lambda c: c == 'NO' or (not c.startswith('NR:') and re.match(r'^No(?!\w)', celda(c)[0]) is not None)
    corta = lambda L: ', '.join(re.sub(r' \(.*\)$', '', f).lower() for f in L[:6]) + (f' y {len(L) - 6} más' if len(L) > 6 else '')
    paginas = []
    for x in vers:
        if x['v'] not in con_pag: continue
        celdas = {f: c for f, c in vj['versiones'][x['v']]['celdas'].items() if c != '=ref'}
        if 'Potencia total del sistema (kW)' in celdas:
            celdas['Potencia total del sistema (CV)'] = cv_desde_kw(celdas['Potencia total del sistema (kW)'])
        celdas['Precio de lista (versión más completa de la tabla)'] = x['p']
        d2 = [[cat, [[f[0]] + [celdas.get(f[0], f[k]) if k == i + 1 else f[k] for k in range(1, len(f))] for f in fs]] for cat, fs in data]
        nuevas = {f: celdas[f] for f in celdas}
        suma = [f for f in vj['filas'] if f in nuevas and f in filas_ref and tilde(nuevas[f]) and no(filas_ref[f])]
        falta = [f for f in vj['filas'] if f in nuevas and f in filas_ref and tilde(filas_ref[f]) and no(nuevas[f])]
        partes = [t for t in (f'suma {corta(suma)}' if suma else '', f'no trae {corta(falta)}' if falta else '') if t]
        intro = (f'Frente a la {ref["n"]}, la versión de la tabla: ' + '; '.join(partes) + '.') if partes else \
            f'Según las fichas, no suma ni pierde equipamiento frente a la {ref["n"]}, la versión de la tabla.'
        ver = {'slug': x['v'], 'nombre': x['n'], 'intro': intro, 'sufijo': sufijo_version(slug, x['v'])}
        paginas.append((x['v'], pagina(i, d2, car, slug, cred, {}, {}, ver=ver, versiones=lista(x['v']))))
    return lista(None), paginas


def generar():
    data, cars, slugs, creditos, colores, videos, extra = leer()
    salida = {}
    pares = rivales(data, cars, slugs)
    vs_de = {}
    for a, b in pares:
        u = f'{slugs[a]}-vs-{slugs[b]}'
        salida[os.path.join(DIR_VS, u + '.html')] = pagina_vs(a, b, data, cars, slugs, creditos)
        for k, o in ((a, b), (b, a)): vs_de.setdefault(k, []).append((u, f"{cars[k]['name']} vs {cars[o]['name']}"))
    s0 = open(os.path.join(RAIZ, 'index.html'), encoding='utf-8').read()
    hist = json.loads(re.search(r'const HISTORIAL_PRECIOS = (\{.*?\});\n', s0).group(1))
    red_json = json.load(open(os.path.join(RAIZ, 'concesionarios.json'), encoding='utf-8'))
    hoy = date.today().isoformat()
    vp = json.loads(re.search(r'/\*versiones:inicio\*/const VERSIONES_PRECIO = (.*?);/\*versiones:fin\*/', s0, re.S).group(1))
    vj = json.load(open(os.path.join(RAIZ, 'versiones.json'), encoding='utf-8'))
    urls_ver = []
    for i, (car, slug, cred) in enumerate(zip(cars, slugs, creditos)):
        lista, paginas_ver = paginas_de_versiones(i, data, car, slug, cred, vp.get(slug, []), vj)
        for v_slug, html in paginas_ver:
            salida[os.path.join(DIR, v_slug + '.html')] = html; urls_ver.append(f'{SITIO}/autos/{v_slug}')
        salida[os.path.join(DIR, slug + '.html')] = pagina(i, data, car, slug, cred, colores, videos, vs_de.get(i, ()), extra, versiones=lista)
        lp = precio_usd(celda(data[0][1][0][i + 1])[0])
        salida[os.path.join(DIR, slug + '.xml')] = rss_auto(car, slug, hist, red_json, hoy, int(lp) if lp else None)
    pag_nov, rss = novedades(cars, slugs)
    salida[os.path.join(RAIZ, 'novedades.html')] = pag_nov
    salida[os.path.join(RAIZ, 'novedades.xml')] = rss
    salida[os.path.join(RAIZ, 'quien-hace-esto.html')] = quien()
    urls = [SITIO + '/', SITIO + '/novedades', SITIO + '/quien-hace-esto'] + [f'{SITIO}/autos/{s}' for s in slugs] + urls_ver + [f'{SITIO}/comparar/{slugs[a]}-vs-{slugs[b]}' for a, b in pares]
    salida[os.path.join(RAIZ, 'sitemap.xml')] = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
                                                 ''.join(f'  <url><loc>{u}</loc></url>\n' for u in urls) + '</urlset>\n')
    salida[os.path.join(RAIZ, 'robots.txt')] = f'User-agent: *\nAllow: /\nSitemap: {SITIO}/sitemap.xml\n'
    # En el pie del comparativo, un link a cada página: así Google las encuentra.
    idx = os.path.join(RAIZ, 'index.html'); s = open(idx, encoding='utf-8').read()
    lista = sorted(zip(cars, slugs), key=lambda cs: cs[0]['name'].lower())
    nav = ('<nav class="todos-autos" aria-label="Página de cada auto"><h2>La página de cada auto</h2><ul>' +
           ''.join(f'<li><a href="/autos/{sl}">{H.escape(c["name"])}</a></li>' for c, sl in lista) + '</ul></nav>')
    s = re.sub(r'(<!-- autos:inicio[^>]*-->\n).*?(<!-- autos:fin -->)', lambda m: m.group(1) + nav + '\n' + m.group(2), s, flags=re.S)
    # Los botones de las categorías de la tabla (2026-11-26, auditoría de rendimiento): escritos en el HTML ya están al primer
    # pintado; creados por el script aparecían después y empujaban la tabla. La categoría del precio no tiene botón (issue #89).
    a = s.index('const DATA = ['); data = json.loads(s[a + 13:s.find('];', a) + 1])
    cat_precio = next(i for i, c in enumerate(data) if any(r[0] == 'Precio de lista (versión más completa de la tabla)' for r in c[1]))
    cats = ('<button type="button" class="cat-btn active" data-cat="all">Todas</button>' +
            ''.join(f'<button type="button" class="cat-btn" data-cat="{i}">{H.escape(c[0])}</button>' for i, c in enumerate(data) if i != cat_precio))
    s = re.sub(r'(<!-- cats:inicio[^>]*-->).*?(<!-- cats:fin -->)', lambda m: m.group(1) + cats + m.group(2), s, flags=re.S)
    s = re.sub(r'(<!-- placas:inicio[^>]*-->).*?(<!-- placas:fin -->)', lambda m: m.group(1) + placas_html(data, cars, slugs) + m.group(2), s, flags=re.S)
    # Resumen de la red oficial por marca (2026-10-10), para mostrar talleres sin bajar los 440 KB de
    # concesionarios.json en la portada. Una marca cuya red no distingue el taller lleva talleres: null.
    red = red_oficial()
    s = re.sub(r'(/\*red:inicio\*/).*?(/\*red:fin\*/)', lambda m: m.group(1) + json.dumps(red, ensure_ascii=False, separators=(',', ':'), sort_keys=True) + m.group(2), s, flags=re.S)
    # Huellas de las fotos: FOTO_V para el script y la miniatura de cada <th> con su ?v=.
    huellas = {sl: fv(sl)[3:] for sl in slugs}
    s = re.sub(r'(/\*fotov:inicio\*/const FOTO_V = ).*?(;/\*fotov:fin\*/)', lambda m: m.group(1) + json.dumps(huellas, separators=(',', ':')) + m.group(2), s, flags=re.S)
    s = re.sub(r'(<img class="car-photo" data-slug="([^"]+)"[^>]*? src="fotos/mini/[^"?]+\.jpg)(?:\?v=[0-9a-f]+)?"',
               lambda m: m.group(1) + fv(m.group(2)) + '"', s)
    salida[idx] = s
    return salida, slugs


if __name__ == '__main__':
    salida, slugs = generar()
    # Lo que quedó de una corrida anterior y ya no se genera (un auto que salió, un par que cambió).
    sobran = sorted(os.path.relpath(os.path.join(d, f), RAIZ) for d in (DIR, DIR_VS) if os.path.isdir(d)
                    for f in os.listdir(d) if f.endswith(('.html', '.xml')) and os.path.join(d, f) not in salida)
    if '--check' in sys.argv:
        viejas = [os.path.relpath(r, RAIZ) for r, t in salida.items() if not os.path.exists(r) or open(r, encoding='utf-8').read() != t]
        if viejas or sobran:
            sys.exit('desactualizadas: ' + ', '.join(viejas + sobran) + '\ncorrer: python3 herramientas-paginas.py')
        print('páginas al día'); sys.exit(0)
    os.makedirs(DIR, exist_ok=True); os.makedirs(DIR_VS, exist_ok=True)
    for r, t in salida.items(): open(r, 'w', encoding='utf-8', newline='\n').write(t)
    for f in sobran: os.remove(os.path.join(RAIZ, f))
    n_vs = sum(1 for r in salida if r.startswith(DIR_VS))
    print(f'{len(slugs)} páginas con su RSS, {n_vs} comparaciones, sitemap.xml y robots.txt')
