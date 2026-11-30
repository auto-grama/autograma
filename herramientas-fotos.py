#!/usr/bin/env python3
"""Fotos del carrusel desde Wikimedia Commons, en tres pasos.

    python3 herramientas-fotos.py buscar [SLUG...]        # baja y procesa candidatas
    python3 herramientas-fotos.py instalar ID:VISTA...    # agrega las aprobadas, con su vista
    python3 herramientas-fotos.py descartar ID "motivo"
    python3 herramientas-fotos.py reorganizar PLAN.tsv    # vistas, repetidas y orden de lo instalado
    python3 herramientas-fotos.py instalar-oficial LISTA.tsv  # fotos de sitios oficiales AR de la marca
    node herramientas-galeria.js SLUG URL...               # baja la galería oficial con el navegador
    python3 herramientas-fotos.py galeria-hoja SLUG       # filtra esas imágenes y arma la hoja para mirarlas
    python3 herramientas-fotos.py descartar-oficial SLUG N "motivo"  # anota por qué no va una de la hoja
    python3 herramientas-fotos.py portada SLUG carrusel N VISTA [conservar VISTA_VIEJA]
    python3 herramientas-fotos.py portada SLUG IMAGEN VISTA "crédito" "fila de fichas-fuentes.tsv" [sin-recorte]
                                                          # cambia la portada (foto 1, miniatura y crédito);
                                                          # con «conservar», la portada vieja pasa al carrusel
    python3 herramientas-fotos.py portada SLUG IMAGEN VISTA CREDITO FILA [sin-recorte] [conservar VISTA_VIEJA]
                                                          # portada nueva desde una imagen; con «conservar», la vieja pasa al carrusel
    python3 herramientas-fotos.py espejar SLUG...         # da vuelta la portada para que la trompa mire a la derecha
    python3 herramientas-fotos.py letras SLUG "x0,y0,x1,y1[,p];…"  # en una espejada, pone al derecho esas zonas con letras
                                                          # (p = pendiente de la superficie en la foto sin espejar)
    python3 herramientas-fotos.py encuadrar IMAGEN SALIDA [espejar "x0,y0,x1,y1[,p];…"]
                                                          # auto sobre fondo blanco: 900 × 570, centrado, 88% del ancho;
                                                          # con «espejar», lo espeja con las letras al derecho antes de achicar
    python3 herramientas-fotos.py recortar IMAGEN SALIDA.png  # saca el fondo con rembg (BiRefNet) y deja el auto sobre blanco
    python3 herramientas-fotos.py reponer SLUG IMAGEN     # cambia solo la imagen de la portada (900 × 570), sin tocar crédito ni fuente
    python3 herramientas-fotos.py desespejar SLUG...      # deshace un espejado hecho por error

Todas las portadas miran al mismo lado (pedido de Mati, 2026-11-10): tres cuartos delantero con la
trompa hacia la DERECHA de la imagen. La que mira a la izquierda se espeja con `espejar`, que da vuelta
la foto 1, la miniatura y la mediana, y suma «imagen espejada» al crédito (CC BY pide avisar los cambios).
Después, `letras` pone al derecho la marca, el modelo, la patente y los emblemas que no son simétricos
(pedido de Mati del 2026-11-11: que no se lean al revés); las cajas van en píxeles de la foto sin espejar.

Cada auto tiene a lo sumo UNA foto por vista (VISTAS, abajo): frente, perfiles, cola,
baúl abierto, tablero, instrumentos, consola, asientos. Dos fotos casi iguales no suman
(pedido del usuario, 2026-10-05). La vista se decide MIRANDO la foto, no por el nombre
del archivo: `instalar` la pide explícita. Lado del perfil = lado del AUTO: si la trompa
apunta a la izquierda de la imagen, se ve el lado izquierdo.

Entre `buscar` e `instalar` hay que MIRAR cada candidata (.fotos-candidatas/ID.jpg).
No hay forma de saltear ese paso: en el lote del 2026-09-22 hubo que descartar 8
de 117 (volantes recortados flotando en blanco, un techo de vidrio con reflejo, un
prototipo camuflado) y ninguno se delataba por tamaño ni por nombre de archivo.

`instalar` es lo único que toca index.html, fotos/ y fotos-fuentes.tsv, y los toca
juntos: FOTOS_POR_AUTO, CREDITOS_POR_FOTO y el manifiesto no pueden desalinearse
porque los escribe el mismo paso. tests/e2e/fotos.spec.js verifica que así sea.

Una candidata cuyo nombre no dice "interior" pero lo es se instala como ID:interior:
para esas `buscar` deja también ID.int.jpg, sin el recorte de Vision, y es la que
se instala. Mirar ESA versión antes de decidir, no la recortada.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from datetime import date

RAIZ = os.path.dirname(os.path.abspath(__file__))
INDEX = os.path.join(RAIZ, 'index.html')
FOTOS = os.path.join(RAIZ, 'fotos')
MANIFIESTO = os.path.join(RAIZ, 'fotos-fuentes.tsv')
DESCARTADAS = os.path.join(RAIZ, 'fotos-descartadas.tsv')
DESCARTADAS_OFICIAL = os.path.join(RAIZ, 'fotos-oficiales-descartadas.tsv')   # rechazos de las galerías de marca
PORTADAS = os.path.join(RAIZ, 'fichas-fuentes.tsv')
CAND = os.path.join(RAIZ, '.fotos-candidatas')      # está en .gitignore
SWIFT = os.path.join(RAIZ, 'herramientas-recortar-fotos.swift')
UA = 'autolofy-comparativo/1.0 (https://github.com/mgorganchian/autolofy)'

# Una foto por vista, en este orden en el carrusel (la portada queda siempre primera).
VISTAS = [('tres-cuartos-delantero', 'Tres cuartos delantero'), ('frente', 'Frente'),
          ('perfil-izquierdo', 'Perfil izquierdo'), ('perfil-derecho', 'Perfil derecho'),
          ('tres-cuartos-trasero', 'Tres cuartos trasero'), ('trasera', 'Atrás'),
          ('baul-abierto', 'Baúl abierto'), ('tablero', 'Tablero'), ('instrumentos', 'Instrumentos'),
          ('consola-central', 'Consola central'), ('asientos-delanteros', 'Asientos delanteros'),
          ('asientos-traseros', 'Plazas traseras')]
CLAVES = [v for v, _ in VISTAS]
INTERIORES = {'tablero', 'instrumentos', 'consola-central', 'asientos-delanteros', 'asientos-traseros'}
MAX_TOTAL = len(VISTAS)
POR_CORRIDA = 14     # candidatas por auto y por corrida: después se elige una por vista

# Nombre con el que Commons conoce al auto cuando difiere del argentino.
# Verificados a mano: Skywell BE11 = Skyworth EV6; Omoda C5 = Omoda 5 (NO el Omoda E5).
# OJO: SWM Tiger EDi es la versión electrificada; el G03F de la tabla es naftero.
ALIAS = {'Skywell BE11': 'Skyworth EV6', 'Omoda C5': 'Omoda 5', 'Ora 03': 'GWM Ora 03',
         'Tank 300': 'GWM Tank 300', 'Maxus eTerron': 'Maxus eTerron 9',
         'SWM G03F': 'SWM Tiger', 'SWM G03F EDi': 'SWM Tiger EDi',
         'Toyota Corolla Cross SEG HEV': 'Toyota Corolla Cross Hybrid',
         'Toyota Yaris Cross SEG HEV': 'Toyota Yaris Cross Hybrid',
         # Tesla (2026-11-20): Commons agrupa por generación (Juniper desde 2025, Highland desde 2023).
         'Tesla Model Y Premium Long Range RWD': 'Tesla Model Y (2025)',
         'Tesla Model 3 Premium Long Range RWD': 'Tesla Model 3 (2023–)'}   # SWM Tiger = G03F (mismo auto, nombre chino; ver fichas-fuentes.tsv)
INTERIOR = re.compile(r'interior|dashboard|cockpit|innenraum|cabin|interieur', re.I)
# Detalles que no sirven como foto del auto.
DETALLE = re.compile(r'\bengine\b|motor bay|badge|emblem|logo|wheel detail|taillight|headlamp|'
                     r'charging port|\bplate\b|steering wheel|camouflage|prototype|spy', re.I)


def imagen(origen, destino, calidad, lado=None, caja=None):
    """Escala a JPEG: con `lado`, el lado mayor a ese tamaño (sips -Z); con `caja` (alto, ancho),
    recortada al centro y llevada a ese tamaño. sips en macOS; Pillow en Windows y Linux
    (2026-11-05: sin sips, la herramienta no corría fuera de la Mac)."""
    if shutil.which('sips'):
        args = ['-Z', str(lado)] if lado else ['-z', str(caja[0]), str(caja[1])]
        r = subprocess.run(['sips', '-s', 'format', 'jpeg', '-s', 'formatOptions', str(calidad)] + args +
                           [origen, '--out', destino], capture_output=True)
        return r.returncode == 0 and os.path.exists(destino) and os.path.getsize(destino) > 0
    from PIL import Image, ImageOps
    try:
        im = Image.open(origen)
        im = ImageOps.exif_transpose(im)
        if im.mode in ('RGBA', 'LA', 'P'):
            im = im.convert('RGBA'); fondo = Image.new('RGB', im.size, 'white'); fondo.paste(im, mask=im.split()[3]); im = fondo
        else: im = im.convert('RGB')
        if lado: im.thumbnail((lado, lado), Image.LANCZOS)
        else: im = ImageOps.fit(im, (caja[1], caja[0]), Image.LANCZOS)
        im.save(destino, 'JPEG', quality=calidad, optimize=True)
        return True
    except Exception as e:
        print(f'{origen}: {e}'); return False


def vista(nombre):
    t = nombre.lower()
    if INTERIOR.search(t): return 'interior'
    if re.search(r'\brear\b|back view', t): return 'trasera'
    if re.search(r'\bside\b|profile', t): return 'lateral'
    if 'front' in t: return 'frente'
    return 'otra'


def leer_index():
    return open(INDEX, encoding='utf-8').read()


def mapa(html, nombre):
    m = re.search(r'(const %s\s*=\s*)(\{.*?\})(;)' % nombre, html, re.S)
    if not m: sys.exit(f'no encontré {nombre} en index.html')
    return m, json.loads(m.group(2))


def autos(html):
    ini = html.index('const CARS = ['); fin = html.index('];', ini)
    nombres = re.findall(r'name:"([^"]+)"', html[ini:fin])
    slugs = re.findall(r'<img class="car-photo" data-slug="([^"]+)"', html)
    if len(nombres) != len(slugs): sys.exit('CARS y los <th> no tienen la misma cantidad de autos')
    return list(zip(slugs, nombres))


def filas_tsv(ruta):
    if not os.path.exists(ruta): return []
    return [l.rstrip('\n').split('\t') for l in open(ruta, encoding='utf-8')
            if l.strip() and not l.startswith('#')]


def ya_vistos(slug=None):
    """Archivos de Commons que ya están en uso o ya se descartaron. Un descarte vale para el auto
    donde se hizo: las fotos de la SWM Tiger EDi se descartaron para la G03F naftera por ser la
    electrificada, y son justo las de la G03F EDi (2026-10-09)."""
    usados = {c[2] for c in filas_tsv(MANIFIESTO) if len(c) > 2}
    usados |= {c[0] for c in filas_tsv(DESCARTADAS) if slug is None or len(c) < 2 or c[1] == slug}
    # Las portadas que vienen de Commons figuran en fichas-fuentes.tsv como
    # "auto <TAB> archivo <TAB> licencia <TAB> autor <TAB> página de Commons".
    usados |= {c[1] for c in filas_tsv(PORTADAS) if len(c) > 4 and 'commons.wikimedia.org' in c[4]}
    return usados


def api(**kw):
    p = {'action': 'query', 'format': 'json', 'generator': 'search', 'gsrnamespace': '6',
         'gsrlimit': '40', 'prop': 'imageinfo', 'iiprop': 'extmetadata|url|size',
         'iiextmetadatafilter': 'LicenseShortName|Artist'}
    p.update(kw)
    req = urllib.request.Request('https://commons.wikimedia.org/w/api.php?' + urllib.parse.urlencode(p),
                                 headers={'User-Agent': UA})
    return json.load(urllib.request.urlopen(req, timeout=45))


def coincide(archivo, modelo):
    # Todos los tokens del modelo tienen que estar en el NOMBRE DEL ARCHIVO, no en la
    # ruta ni en la descripción: una vez "01" matcheó por ser el mes de /2026/01/.
    return all(re.search(r'(?<![a-z0-9])' + re.escape(w) + r'(?![a-z0-9])', archivo, re.I)
               for w in re.split(r'[\s&]+', modelo) if w)


def procesar(crudo, salida, es_interior):
    if es_interior:
        # Los interiores NO pasan por Vision: el recorte por sujeto les saca el
        # tablero y deja el volante flotando en blanco.
        return imagen(crudo, salida, 62, lado=900)
    else:
        binario = os.path.join(CAND, 'recortar')
        if not os.path.exists(binario):
            subprocess.run(['swiftc', '-O', SWIFT, '-o', binario], check=True, capture_output=True)
        r = subprocess.run([binario, crudo, salida, '900', '570', '0.62', '0.06'], capture_output=True)
    return r.returncode == 0 and os.path.getsize(salida) > 0 if os.path.exists(salida) else False


def vistas_actuales(html):
    """VISTAS_POR_FOTO: por auto, la vista de cada foto en orden (la 0 es la portada)."""
    m = re.search(r'const VISTAS_POR_FOTO\s*=\s*(\{.*?\});', html, re.S)
    return json.loads(m.group(1)) if m else {}


def categorias(modelo):
    """Categorías de Commons cuyo nombre trae todos los tokens del modelo, y sus archivos."""
    try:
        d = api(gsrsearch=modelo, gsrnamespace='14', gsrlimit='10', prop='info')
    except Exception:
        return []
    cats = [p['title'] for p in (d.get('query', {}).get('pages') or {}).values() if coincide(p['title'][9:], modelo)]
    archivos = []
    for c in cats[:3]:
        p = {'action': 'query', 'format': 'json', 'generator': 'categorymembers', 'gcmtitle': c, 'gcmtype': 'file',
             'gcmlimit': '200', 'prop': 'imageinfo', 'iiprop': 'extmetadata|url|size',
             'iiextmetadatafilter': 'LicenseShortName|Artist'}
        req = urllib.request.Request('https://commons.wikimedia.org/w/api.php?' + urllib.parse.urlencode(p), headers={'User-Agent': UA})
        try: archivos += list((json.load(urllib.request.urlopen(req, timeout=45)).get('query', {}).get('pages') or {}).values())
        except Exception: pass
        time.sleep(0.35)
    return archivos


def buscar(solo=()):
    html = leer_index()
    _, fpa = mapa(html, 'FOTOS_POR_AUTO')
    vpf = vistas_actuales(html)
    # Sin autos pedidos, corrida completa desde cero. Con autos pedidos, se suman a las
    # candidatas que ya había (así se puede buscar por tandas sin perder lo anterior).
    if not solo: shutil.rmtree(CAND, ignore_errors=True)
    os.makedirs(CAND, exist_ok=True)
    ruta = os.path.join(CAND, 'candidatas.tsv')
    previas = [c for c in filas_tsv(ruta) if c[1] not in solo] if solo else []
    elegidas = []
    for slug, nombre in autos(html):
        if solo and slug not in solo: continue
        n_auto = 0
        faltan = [v for v in CLAVES if v not in vpf.get(slug, [])]
        if not faltan or fpa.get(slug, 1) >= MAX_TOTAL: continue
        modelo = ALIAS.get(nombre, nombre)
        vistos = ya_vistos(slug)
        hallados = {}
        paginas = []
        for q in (modelo, modelo + ' interior', modelo + ' rear', modelo + ' dashboard'):
            try: paginas += list((api(gsrsearch=q).get('query', {}).get('pages') or {}).values())
            except Exception as e: print(f'# {nombre}: Commons no respondió ({e})', file=sys.stderr)
            time.sleep(0.35)
        de_categoria = categorias(modelo)
        for p in paginas + de_categoria:
            t = p['title'][5:]
            if t in vistos or t in hallados: continue
            if not re.search(r'\.(jpe?g|png)$', t, re.I) or DETALLE.search(t): continue
            # Por búsqueda, el modelo tiene que estar en el nombre del archivo; por categoría
            # alcanza con la categoría (muchos archivos se llaman IMG_1234.jpg). La versión
            # se verifica igual al mirar la foto.
            if p not in de_categoria and not coincide(t, modelo): continue
            ii = (p.get('imageinfo') or [{}])[0]
            if ii.get('width', 0) < 1100: continue
            em = ii.get('extmetadata', {})
            lic = em.get('LicenseShortName', {}).get('value', '')
            if not lic or 'fair use' in lic.lower(): continue
            autor = re.sub(r'<[^>]+>', '', em.get('Artist', {}).get('value', '')).strip()
            autor = re.sub(r'\s+', ' ', autor)[:60]
            if not autor: continue      # sin autor no se puede atribuir
            hallados[t] = (vista(t), lic, autor, ii['width'] * ii['height'])
        for t, (v, lic, autor, area) in sorted(hallados.items(), key=lambda kv: -kv[1][3])[:POR_CORRIDA]:
            elegidas.append((f'{slug}~{n_auto:02d}', slug, v, t, lic, autor)); n_auto += 1
    listas = []
    for cid, slug, v, t, lic, autor in elegidas:
        crudo = os.path.join(CAND, cid + '.orig')
        url = 'https://commons.wikimedia.org/wiki/Special:FilePath/' + urllib.parse.quote(t) + '?width=1600'
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=90) as r, \
                 open(crudo, 'wb') as f:
                f.write(r.read())
        except Exception as e:
            print(f'# {cid}: no se pudo bajar ({e})', file=sys.stderr); continue
        # Dos versiones: recortada por Vision sobre blanco (exteriores) y sin recorte
        # (interiores: Vision deja el volante flotando). La vista decide cuál se instala.
        if procesar(crudo, os.path.join(CAND, cid + '.jpg'), False) | procesar(crudo, os.path.join(CAND, cid + '.int.jpg'), True):
            listas.append((cid, slug, v, t, lic, autor))
        os.remove(crudo)
    with open(ruta, 'w', encoding='utf-8', newline='\n') as f:
        for fila in previas + listas: f.write('\t'.join(fila) + '\n')
    print(f'{len(listas)} candidatas en {CAND}/ — mirá cada una antes de instalar o descartar:')
    for cid, slug, v, t, lic, autor in listas:
        print(f'  {cid}  {t}  ({lic}, {autor})')


def candidatas():
    ruta = os.path.join(CAND, 'candidatas.tsv')
    if not os.path.exists(ruta): sys.exit('no hay candidatas: correr primero "buscar"')
    return {c[0]: c for c in filas_tsv(ruta)}


def estado(html):
    """Por auto, la lista de fotos instaladas: [{archivo, vista, cred, fila}] (la 0 es la portada)."""
    _, fpa = mapa(html, 'FOTOS_POR_AUTO')
    _, cred = mapa(html, 'CREDITOS_POR_FOTO')
    vpf = vistas_actuales(html)
    man = {c[0]: c for c in filas_tsv(MANIFIESTO)}
    out = {}
    for slug, _ in autos(html):
        n = fpa.get(slug, 1)
        vs = vpf.get(slug) or []
        out[slug] = [{'archivo': f'{slug}-{k + 1}.jpg', 'vista': vs[k] if k < len(vs) else 'sin-vista',
                      'cred': (cred.get(slug) or [''] * n)[k] if k < len(cred.get(slug) or []) else '',
                      'fila': man.get(f'{slug}-{k + 1}.jpg')} for k in range(n)]
    return out


def escribir(html, cambios, nuevas_descartadas=()):
    """Reescribe, para los autos de `cambios`, los archivos de fotos/, FOTOS_POR_AUTO,
    CREDITOS_POR_FOTO, VISTAS_POR_FOTO y fotos-fuentes.tsv, todo junto. Cada foto se
    ubica por el orden de VISTAS (la portada queda primera). Valida antes de escribir."""
    _, fpa = mapa(html, 'FOTOS_POR_AUTO')
    _, cred = mapa(html, 'CREDITOS_POR_FOTO')
    vpf = vistas_actuales(html)
    man = filas_tsv(MANIFIESTO)
    cab = [l for l in open(MANIFIESTO, encoding='utf-8') if l.startswith('#')]
    renombres = []
    for slug, fotos in cambios.items():
        portada, resto = fotos[0], fotos[1:]
        for f in fotos:
            if f['vista'] not in CLAVES: sys.exit(f'{slug}: vista desconocida {f["vista"]!r}')
        if len({f['vista'] for f in fotos}) != len(fotos): sys.exit(f'{slug}: dos fotos con la misma vista')
        if len(fotos) > MAX_TOTAL: sys.exit(f'{slug}: más de {MAX_TOTAL} fotos')
        resto.sort(key=lambda f: CLAVES.index(f['vista']))
        orden = [portada] + resto
        for k, f in enumerate(orden):
            destino = f'{slug}-{k + 1}.jpg'
            renombres.append((f.get('origen') or os.path.join(FOTOS, f['archivo']), destino, f))
        fpa[slug] = len(orden)
        if len(orden) > 1: cred[slug] = [''] + [f['cred'] for f in resto]
        else: cred.pop(slug, None)
        vpf[slug] = [f['vista'] for f in orden]
    tocados = set(cambios)
    # Copiar primero a temporales: renombrar en el lugar pisaría fotos que todavía no se movieron.
    tmp = os.path.join(FOTOS, '.reorganizar'); os.makedirs(tmp, exist_ok=True)
    for i, (origen, destino, f) in enumerate(renombres): shutil.copyfile(origen, os.path.join(tmp, f'{i}.jpg'))
    for slug in tocados:
        for a in os.listdir(FOTOS):
            if re.fullmatch(re.escape(slug) + r'-\d+\.jpg', a): os.remove(os.path.join(FOTOS, a))
    for i, (origen, destino, f) in enumerate(renombres): shutil.move(os.path.join(tmp, f'{i}.jpg'), os.path.join(FOTOS, destino))
    os.rmdir(tmp)
    # Manifiesto: fuera las filas de los autos tocados, adentro las nuevas en orden.
    filas = [c for c in man if c[0].rsplit('-', 1)[0] not in tocados]
    for origen, destino, f in renombres:
        if f['fila'] and not destino.endswith('-1.jpg'): filas.append([destino, f['vista']] + f['fila'][2:])
    filas.sort(key=lambda c: (c[0].rsplit('-', 1)[0], int(c[0].rsplit('-', 1)[1][:-4])))
    with open(MANIFIESTO, 'w', encoding='utf-8', newline='\n') as fh:
        fh.writelines(cab); fh.writelines('\t'.join(c) + '\n' for c in filas)
    for nombre, valor in (('FOTOS_POR_AUTO', fpa), ('CREDITOS_POR_FOTO', cred)):
        m, _ = mapa(html, nombre)
        html = html[:m.start(2)] + json.dumps(valor, ensure_ascii=False, separators=(',', ':')) + html[m.end(2):]
    js = 'const VISTAS_POR_FOTO = ' + json.dumps(vpf, ensure_ascii=False, separators=(',', ':')) + ';'
    m = re.search(r'const VISTAS_POR_FOTO\s*=\s*\{.*?\};', html, re.S)
    if m: html = html[:m.start()] + js + html[m.end():]
    else:
        m, _ = mapa(html, 'FOTOS_POR_AUTO')
        fin = html.index('\n', m.end())
        html = html[:fin + 1] + '// Vista de cada foto, en orden (la 0 es la portada). La escribe herramientas-fotos.py.\n' + js + '\n' + html[fin + 1:]
    open(INDEX, 'w', encoding='utf-8', newline='\n').write(html)
    if nuevas_descartadas:
        with open(DESCARTADAS, 'a', encoding='utf-8', newline='\n') as fh:
            for fila in nuevas_descartadas: fh.write('\t'.join(fila) + '\n')


def instalar(ids):
    cands = candidatas()
    html = leer_index()
    est = estado(html)
    cambios = {}
    for arg in ids:
        cid, _, v = arg.partition(':')
        sin_recorte = v.endswith('!'); v = v.rstrip('!')
        if cid not in cands: sys.exit(f'{cid}: no es una candidata de esta corrida')
        if v not in CLAVES: sys.exit(f'{cid}: falta la vista o no existe ({v!r}); usar ID:VISTA con una de {", ".join(CLAVES)}')
        _, slug, _, t, lic, autor = cands[cid]
        fotos = cambios.setdefault(slug, [dict(f) for f in est[slug]])
        if any(f['vista'] == v for f in fotos): sys.exit(f'{cid}: {slug} ya tiene una foto de {v}')
        pagina = 'https://commons.wikimedia.org/wiki/File:' + urllib.parse.quote(t.replace(' ', '_'), safe="(),'!_-.~")
        origen = os.path.join(CAND, cid + ('.int.jpg' if v in INTERIORES or sin_recorte else '.jpg'))
        if not os.path.exists(origen): sys.exit(f'{cid}: falta {origen}')
        fotos.append({'archivo': None, 'origen': origen, 'vista': v, 'cred': f'Foto: {autor} · {lic} · Wikimedia Commons',
                      'fila': ['', v, t, lic, autor, pagina]})
    escribir(html, cambios)
    for slug, fotos in cambios.items(): print(f'{slug}: {len(fotos)} fotos')


def reorganizar(plan):
    """PLAN.tsv: archivo <TAB> vista <TAB> queda|quita <TAB> motivo. Una fila por foto de
    cada auto que se toque. Las que se quitan van a fotos-descartadas.tsv con su motivo."""
    html = leer_index()
    est = estado(html)
    por_auto, descartes = {}, []
    for c in filas_tsv(plan):
        archivo, v, accion = c[0], c[1], c[2]
        motivo = c[3] if len(c) > 3 else ''
        slug = archivo.rsplit('-', 1)[0]
        f = next((x for x in est[slug] if x['archivo'] == archivo), None)
        if not f: sys.exit(f'{archivo}: no está instalada')
        por_auto.setdefault(slug, {})[archivo] = (v, accion, motivo)
    cambios = {}
    for slug, decis in por_auto.items():
        if set(decis) != {f['archivo'] for f in est[slug]}: sys.exit(f'{slug}: el plan tiene que traer TODAS sus fotos')
        fotos = []
        for f in est[slug]:
            v, accion, motivo = decis[f['archivo']]
            if accion == 'quita':
                if f['archivo'].endswith('-1.jpg'): sys.exit(f'{f["archivo"]}: la portada no se quita desde acá')
                if f['fila']: descartes.append([f['fila'][2], slug, motivo or 'repetida', date.today().isoformat()])
                continue
            if accion != 'queda': sys.exit(f'{f["archivo"]}: acción {accion!r} (queda o quita)')
            fotos.append(dict(f, vista=v))
        cambios[slug] = fotos
    escribir(html, cambios, descartes)
    print(f'{len(cambios)} autos reorganizados; {len(descartes)} fotos quitadas')


def portada(slug, args):
    """Cambia la portada: fotos/<slug>-1.jpg, la miniatura fotos/mini/<slug>.jpg, el data-credito del <th>,
    VISTAS_POR_FOTO[slug][0] y la fila de la portada en fichas-fuentes.tsv, todo junto.
    Con "carrusel N" sube la foto N del carrusel (sale del carrusel); si no, procesa IMAGEN."""
    import tempfile
    html = leer_index()
    nombre = dict(autos(html))[slug]
    est = estado(html)[slug]
    if args[0] == 'carrusel':
        n, v = int(args[1]), args[2]
        f = est[n - 1]
        if not f['fila']: sys.exit(f'{slug}-{n}.jpg no tiene fila en fotos-fuentes.tsv')
        origen = os.path.join(FOTOS, f['archivo'])
        credito = f['cred']
        # Commons: archivo, licencia, autor, página. Oficial: imagen y página (db/cargar2.mjs las lee así).
        fila = [nombre, f['fila'][2], f['fila'][5]] if f['fila'][3] == LICENCIA_OFICIAL else [nombre] + f['fila'][2:]
        resto = [x for k, x in enumerate(est[1:], start=2) if k != n]
        if args[3:4] == ['conservar']:
            # La portada vieja no se pierde: entra al carrusel con su vista, su crédito y su fuente.
            vv = args[4]
            if vv not in CLAVES or vv == v: sys.exit(f'vista de la portada vieja inválida: {vv!r}')
            cred_v, fila_v = fuente_portada(html, slug, nombre)
            resto.append({'archivo': f'{slug}-1.jpg', 'vista': vv, 'cred': cred_v, 'fila': ['', vv] + fila_v})
    else:
        img, v, credito, fila_txt = args[0], args[1], args[2], args[3]
        origen = os.path.join(CAND, 'portada-' + slug + '.jpg'); os.makedirs(CAND, exist_ok=True)
        # Sin recorte, la portada se guarda en 90 y no en 62 como los interiores: espejar y letras la vuelven a
        # guardar, y con 62 las letras chicas (la chapa de la S10) quedaban borrosas (2026-11-29).
        ok = imagen(img, origen, 90, lado=900) if 'sin-recorte' in args[4:] else procesar(img, origen, False)
        if not ok: sys.exit('no se pudo procesar ' + img)
        fila = fila_txt.split('\t')
        if fila[0] != nombre: sys.exit(f'la fila tiene que empezar con el nombre exacto: {nombre!r}')
        resto = est[1:]
        if 'conservar' in args[4:]:
            # Igual que con «carrusel»: la portada vieja pasa al carrusel con su vista, su crédito y su fuente (2026-11-21).
            vv = args[args.index('conservar', 4) + 1]
            if vv not in CLAVES or vv == v: sys.exit(f'vista de la portada vieja inválida: {vv!r}')
            if any(x['vista'] == vv for x in resto): sys.exit(f'{slug}: el carrusel ya tiene una foto de {vv}')
            cred_v, fila_v = fuente_portada(html, slug, nombre)
            resto = resto + [{'archivo': f'{slug}-1.jpg', 'vista': vv, 'cred': cred_v, 'fila': ['', vv] + fila_v}]
    if v not in CLAVES: sys.exit(f'vista desconocida {v!r}')
    if any(x['vista'] == v for x in resto): sys.exit(f'{slug}: el carrusel ya tiene una foto de {v}; sacala antes con reorganizar')
    tmp = tempfile.mkdtemp()
    shutil.copyfile(origen, os.path.join(tmp, 'p.jpg'))
    miniatura = os.path.join(tmp, 'm.jpg')
    if not imagen(os.path.join(tmp, 'p.jpg'), miniatura, 70, caja=(190, 300)): sys.exit('no se pudo armar la miniatura')
    # La miniatura vive en fotos/mini/<slug>.jpg (2026-10-06: embebidas pesaban 1,3 MB).
    shutil.copyfile(miniatura, os.path.join(FOTOS, 'mini', slug + '.jpg'))
    # Y la mediana de 480 px, la que se ve en el celular (2026-10-10: la de 900 px pesaba de más).
    mediana = os.path.join(tmp, 'med.jpg')
    if not imagen(os.path.join(tmp, 'p.jpg'), mediana, 72, caja=(304, 480)): sys.exit('no se pudo armar la mediana')
    os.makedirs(os.path.join(FOTOS, 'med'), exist_ok=True)
    shutil.copyfile(mediana, os.path.join(FOTOS, 'med', slug + '.jpg'))
    m = re.search(r'<img class="car-photo" data-slug="%s"[^>]*>' % re.escape(slug), html)
    if not m: sys.exit('no encontré la miniatura de ' + slug)
    tag = re.sub(r' data-credito="[^"]*"', '', m.group(0))
    if credito: tag = tag.replace(' alt=""', ' alt="" data-credito="' + credito.replace('"', '&quot;') + '"', 1)
    html = html[:m.start()] + tag + html[m.end():]
    open(INDEX, 'w', encoding='utf-8', newline='\n').write(html)
    # La portada nueva entra como foto 1; el carrusel se reescribe sin la que subió.
    nueva = {'archivo': None, 'origen': os.path.join(tmp, 'p.jpg'), 'vista': v, 'cred': '', 'fila': None}
    escribir(html, {slug: [nueva] + [dict(x) for x in resto]})
    # fichas-fuentes.tsv: fuera la fila de la portada vieja, adentro la nueva.
    lineas = open(PORTADAS, encoding='utf-8').read().split('\n')
    es_portada = lambda c: len(c) > 1 and c[0] == nombre and re.search(r'\.(jpe?g|png|webp)$|^tapa de |^página |^foto del auto', c[1], re.I)
    quedan = [l for l in lineas if not es_portada(l.split('\t'))]
    while quedan and not quedan[-1].strip(): quedan.pop()
    if '# PORTADAS CAMBIADAS DESPUÉS (herramientas-fotos.py portada)' not in quedan:
        quedan += ['', '# PORTADAS CAMBIADAS DESPUÉS (herramientas-fotos.py portada)']
    quedan.append('\t'.join(fila))
    open(PORTADAS, 'w', encoding='utf-8', newline='\n').write('\n'.join(quedan) + '\n')
    print(f'{slug}: portada nueva ({v}); {len(lineas) - len(quedan) + 1 + (0 if len(lineas) else 0)} fila(s) de portada vieja quitadas')


LICENCIA_OFICIAL = 'material oficial de la marca'


def es_fila_portada(c, nombre):
    return len(c) > 1 and c[0] == nombre and re.search(r'\.(jpe?g|png|webp)$|^tapa de |^página |^foto del auto', c[1], re.I)


def fuente_portada(html, slug, nombre):
    """Crédito y fila de fotos-fuentes.tsv (sin archivo ni vista) de la portada actual, para pasarla al
    carrusel. Sale de su fila en fichas-fuentes.tsv: Commons (archivo, licencia, autor, página) o
    material oficial (la URL de la imagen, o la del PDF de donde salió la tapa)."""
    m = re.search(r'<img class="car-photo" data-slug="%s"[^>]*>' % re.escape(slug), html)
    cred = re.search(r'data-credito="([^"]*)"', m.group(0)) if m else None
    cred = cred.group(1).replace('&quot;', '"') if cred else ''
    filas = [l.split('\t') for l in open(PORTADAS, encoding='utf-8').read().split('\n')]
    c = next((x for x in reversed(filas) if es_fila_portada(x, nombre)), None)
    if not c: sys.exit(f'{slug}: la portada no tiene fila en fichas-fuentes.tsv')
    # Un crédito que es solo la nota del espejado no dice de quién es la foto: se le antepone el de la fuente.
    nota = cred if cred and not cred.startswith('Foto:') else ''
    if nota: cred = ''
    def con_nota(c_): return f'{c_} · {nota[0].lower() + nota[1:]}' if nota else c_
    if len(c) >= 5 and c[4].startswith('https://commons.wikimedia.org/'):
        return con_nota(cred or f'Foto: {c[3]} · {c[2]} · Wikimedia Commons'), c[1:5]
    url = next((x for x in c[1:] if x.startswith('https://')), None) or next(
        (re.search(r'https://\S+', x).group(0) for x in c[1:] if re.search(r'https://\S+', x)), None)
    if not url:
        pdf = re.search(r'(?:^tapa de |^página \d+ de )(.+)$', c[1])
        url = pdf and next((x[2] for x in filas if len(x) > 2 and x[1] == pdf.group(1) and x[2].startswith('https://')), None)
    if not url: sys.exit(f'{slug}: no encontré la URL de la portada en fichas-fuentes.tsv')
    marca = re.match(r'Foto: (.+?) · ', cred)
    if marca: marca = marca.group(1)
    else:
        ini = html.index('const CARS = [')
        b = re.search(r'name:"%s"[^}]*brand:"([^"]+)"' % re.escape(nombre), html[ini:]).group(1)
        marca = f'{b} Argentina'
    return con_nota(cred or f'Foto: {marca} · {LICENCIA_OFICIAL} · sitio oficial'), [url, LICENCIA_OFICIAL, marca, url]


ESPEJADA = 'imagen espejada'


def espejar(slugs):
    """Da vuelta horizontalmente la portada (foto 1, miniatura y mediana) para que la trompa mire a la
    derecha, como en el resto de las portadas, y lo dice en su crédito. No se espeja dos veces."""
    from PIL import Image, ImageOps
    html = leer_index()
    for slug in slugs:
        m = re.search(r'<img class="car-photo" data-slug="%s"[^>]*>' % re.escape(slug), html)
        if not m: sys.exit('no encontré la miniatura de ' + slug)
        tag = m.group(0)
        cred = re.search(r' data-credito="([^"]*)"', tag)
        if cred and ESPEJADA in cred.group(1): sys.exit(f'{slug}: ya está espejada')
        for ruta, calidad in ((os.path.join(FOTOS, f'{slug}-1.jpg'), 85), (os.path.join(FOTOS, 'mini', slug + '.jpg'), 70),
                              (os.path.join(FOTOS, 'med', slug + '.jpg'), 72)):
            if not os.path.exists(ruta): continue
            im = Image.open(ruta); im.load()
            ImageOps.mirror(im.convert('RGB')).save(ruta, 'JPEG', quality=calidad, optimize=True, progressive=True)
        if cred: nuevo = tag.replace(cred.group(0), f' data-credito="{cred.group(1)} · {ESPEJADA}"', 1)
        else: nuevo = tag.replace(' alt=""', f' alt="" data-credito="{ESPEJADA[0].upper() + ESPEJADA[1:]}"', 1)
        html = html[:m.start()] + nuevo + html[m.end():]
        print(f'{slug}: espejada')
    open(INDEX, 'w', encoding='utf-8', newline='\n').write(html)


LETRAS = 'letras al derecho'


def recortar(origen, salida, modelo='birefnet-general'):
    """Saca el fondo de una foto de ambiente con rembg y BiRefNet y deja el auto sobre blanco, sin sombra
    (2026-11-30, pedido de Sebastián: el recorte de Vision dejaba ruedas deformes, aureolas y sombras negras en
    la S10, el Onix Plus, el Tiggo 4 Pro, el RAV4 y el Tera). Después va `encuadrar`. Necesita
    `pip install "rembg[cpu]"` (la primera vez baja el modelo, ~1 GB, a ~/.u2net); conviene un entorno aparte."""
    try:
        from rembg import new_session, remove
    except ImportError:
        sys.exit('falta rembg: pip install "rembg[cpu]" (mejor en un entorno aparte) y correr con ese python')
    from PIL import Image
    im = Image.open(origen).convert('RGB')
    cut = remove(im, session=new_session(modelo), post_process_mask=True)
    fondo = Image.new('RGB', cut.size, 'white')
    fondo.paste(cut, mask=cut.split()[3])
    fondo.save(salida)
    print(f'{salida}: recortada con {modelo}')


def encuadrar(origen, salida, cajas=None, ancho=900, alto=570, ocupa=0.88, umbral=18):
    """Para una imagen de estudio sobre fondo blanco (el render de las tarjetas de versión o del menú del
    sitio oficial): recorta al auto y lo centra en 900 × 570 ocupando el 88% del ancho, como las portadas recortadas por Vision (o el 90% del alto si
    es más alto), sin recortar nada del auto ni pasar por Vision (2026-11-29, pedido de Sebastián: que las
    portadas se vean parejas, como en elcerokm.com). Devuelve (caja del auto en el origen, escala, desplazamiento)
    para pasar coordenadas del origen a la portada: x' = (x − caja[0])·escala + desplazamiento[0].
    Con CAJAS («x0,y0,x1,y1[,p];…» en píxeles del origen, como en `letras`) además la espeja y pone las letras al
    derecho a la resolución del origen, antes de achicarla; el crédito de `portada` tiene que decir entonces
    «imagen espejada con las letras al derecho»."""
    from PIL import Image, ImageChops
    im = Image.open(origen)
    if im.mode in ('RGBA', 'LA', 'P'):
        im = im.convert('RGBA'); fondo = Image.new('RGB', im.size, 'white'); fondo.paste(im, mask=im.split()[3]); im = fondo
    im = im.convert('RGB')
    if cajas:
        from PIL import ImageOps
        im = _letras_al_derecho(ImageOps.mirror(im), cajas, origen)
    marca = ImageChops.difference(im, Image.new('RGB', im.size, 'white')).convert('L').point(lambda v: 255 if v > umbral else 0)
    caja = marca.getbbox()
    if not caja: sys.exit(f'{origen}: no encontré el auto sobre el fondo blanco')
    esquinas = [im.getpixel(p) for p in ((0, 0), (im.width - 1, 0), (0, im.height - 1), (im.width - 1, im.height - 1))]
    if any(min(c) < 235 for c in esquinas): sys.exit(f'{origen}: el fondo no es blanco; encuadrar es para imágenes de estudio')
    auto = im.crop(caja)
    esc = min(ancho * ocupa / auto.width, alto * 0.90 / auto.height)
    auto = auto.resize((round(auto.width * esc), round(auto.height * esc)), Image.LANCZOS)
    lienzo = Image.new('RGB', (ancho, alto), 'white')
    dx, dy = (ancho - auto.width) // 2, (alto - auto.height) // 2
    lienzo.paste(auto, (dx, dy))
    lienzo.save(salida, 'JPEG', quality=90, optimize=True, progressive=True)
    print(f'{salida}: auto {caja}, escala {esc:.4f}, desplazamiento ({dx}, {dy})')
    return caja, esc, (dx, dy)


def _tag_portada(html, slug):
    m = re.search(r'<img class="car-photo" data-slug="%s"[^>]*>' % re.escape(slug), html)
    if not m: sys.exit('no encontré la miniatura de ' + slug)
    return m, re.search(r' data-credito="([^"]*)"', m.group(0))


def _rehacer_chicas(slug):
    """Vuelve a armar la miniatura y la mediana desde la portada de 900 px, como lo hace `portada`."""
    import tempfile
    tmp = tempfile.mkdtemp()
    p = os.path.join(FOTOS, f'{slug}-1.jpg')
    for sub, cal, caja in (('mini', 70, (190, 300)), ('med', 72, (304, 480))):
        dest = os.path.join(tmp, sub + '.jpg')
        if not imagen(p, dest, cal, caja=caja): sys.exit(f'no se pudo armar fotos/{sub}/{slug}.jpg')
        shutil.copyfile(dest, os.path.join(FOTOS, sub, slug + '.jpg'))


def _letras_al_derecho(espejada, cajas, quien, borde=3):
    """Sobre una imagen ya espejada, vuelve a dar vuelta cada zona de CAJAS («x0,y0,x1,y1[,p];…», en píxeles de la
    imagen SIN espejar) a lo largo de su plano. Ver `letras`."""
    from PIL import Image, ImageFilter, ImageDraw
    W, H = espejada.size
    actual = espejada.copy()
    for caja in cajas.split(';'):
        v = caja.split(',')
        if len(v) not in (4, 5): sys.exit(f'{quien}: caja mal escrita: {caja}')
        x0, y0, x1, y1 = (int(x) for x in v[:4])
        p = float(v[4]) if len(v) == 5 else 0.0
        if not (0 <= x0 < x1 <= W and 0 <= y0 < y1 <= H): sys.exit(f'{quien}: caja fuera de la foto: {caja}')
        if abs(p) > 1: sys.exit(f'{quien}: pendiente fuera de rango: {caja}')
        # La caja en la espejada y la pendiente del plano ahí (cambia de signo al espejar).
        bx0, bx1, s = W - x1, W - x0, -p
        cx = (bx0 + bx1) / 2
        # AFFINE pide, para cada píxel de salida, de dónde leer: la misma involución (es su propia inversa).
        vuelta = espejada.transform(espejada.size, Image.AFFINE, (-1, 0, 2 * cx, -2 * s, 1, 2 * s * cx),
                                    resample=Image.BICUBIC)
        mascara = Image.new('L', espejada.size, 0)
        ImageDraw.Draw(mascara).rectangle((bx0 + borde, y0 + borde, bx1 - 1 - borde, y1 - 1 - borde), fill=255)
        actual = Image.composite(vuelta, actual, mascara.filter(ImageFilter.GaussianBlur(borde / 1.5)))
    return actual


def letras(slug, cajas):
    """En una portada espejada, vuelve a poner al derecho las letras (marca, modelo, patente) y los emblemas que no
    son simétricos, para que no se lean al revés (pedido de Mati del 2026-11-11). CAJAS: «x0,y0,x1,y1[,p];…» en
    píxeles de la foto ORIGINAL, sin espejar, de 900 px de ancho. `p` es la pendiente de las líneas horizontales
    de la superficie donde está la zona, medida en la foto original (dy/dx; 0 si se omite): en un costado que se
    aleja, la chapa de una trompa en tres cuartos. Cada zona se vuelve a dar vuelta a lo largo de ese plano
    (x → −x, y → y − 2·p'·x alrededor del centro, con p' = −p, la pendiente en la espejada), así las letras quedan
    al derecho y con la inclinación de la carrocería; pegar el recorte derecho en un rectángulo (lo que daba
    `p = 0` en una superficie inclinada) dejaba la patente torcida respecto del paragolpes (pedido de Sebastián
    del 2026-11-29). El borde va difuminado. Rehace la miniatura y la mediana y lo dice en el crédito.
    A 900 px las letras chicas (una chapa de 9 letras en 45 px) se deforman al rehacerlas: si la portada sale de
    una imagen de estudio más grande, conviene `encuadrar … espejar CAJAS`, que lo hace antes de achicar."""
    from PIL import Image
    html = leer_index()
    m, cred = _tag_portada(html, slug)
    if not cred or ESPEJADA not in cred.group(1).lower(): sys.exit(f'{slug}: la portada no está espejada')
    if LETRAS in cred.group(1): sys.exit(f'{slug}: ya tiene las letras corregidas')
    ruta = os.path.join(FOTOS, f'{slug}-1.jpg')
    actual = Image.open(ruta).convert('RGB')
    W, H = actual.size
    if W != 900: sys.exit(f'{slug}: la portada mide {W} px de ancho, no 900')
    actual = _letras_al_derecho(actual, cajas, slug)
    actual.save(ruta, 'JPEG', quality=85, optimize=True, progressive=True)
    _rehacer_chicas(slug)
    viejo = cred.group(1)
    # Conserva la mayúscula de «Imagen espejada» cuando el crédito empieza con ella.
    nuevo = re.sub(ESPEJADA, lambda mo: f'{mo.group(0)} con las {LETRAS}', viejo, count=1, flags=re.I)
    html = html[:m.start()] + m.group(0).replace(cred.group(0), f' data-credito="{nuevo}"', 1) + html[m.end():]
    open(INDEX, 'w', encoding='utf-8', newline='\n').write(html)
    print(f'{slug}: {len(cajas.split(";"))} zonas al derecho')


def reponer(slug, imagen_):
    """Cambia solo la imagen de la portada (fotos/<slug>-1.jpg, la miniatura y la mediana) por IMAGEN, de 900 × 570,
    sin tocar su crédito ni su fuente: para volver a procesar la misma foto (2026-11-29: las letras de las portadas
    espejadas rehechas sobre su plano con `encuadrar … espejar`, desde la portada sin espejar que guarda git).
    Si la imagen está espejada, el crédito ya tiene que decirlo."""
    from PIL import Image
    html = leer_index()
    m, cred = _tag_portada(html, slug)
    im = Image.open(imagen_).convert('RGB')
    if im.size != (900, 570): sys.exit(f'{slug}: la imagen mide {im.size}, no 900 × 570')
    im.save(os.path.join(FOTOS, f'{slug}-1.jpg'), 'JPEG', quality=88, optimize=True, progressive=True)
    _rehacer_chicas(slug)
    print(f'{slug}: portada repuesta ({cred.group(1) if cred else "sin crédito"})')


def desespejar(slugs):
    """Deshace `espejar` en una portada que se espejó por error (la trompa ya miraba a la derecha)."""
    from PIL import Image, ImageOps
    html = leer_index()
    for slug in slugs:
        m, cred = _tag_portada(html, slug)
        if not cred or ESPEJADA not in cred.group(1).lower(): sys.exit(f'{slug}: no está espejada')
        if LETRAS in cred.group(1): sys.exit(f'{slug}: tiene letras corregidas; volvé a instalar la portada')
        ruta = os.path.join(FOTOS, f'{slug}-1.jpg')
        ImageOps.mirror(Image.open(ruta).convert('RGB')).save(ruta, 'JPEG', quality=85, optimize=True, progressive=True)
        _rehacer_chicas(slug)
        resto = re.sub(r'(?: · )?' + ESPEJADA, '', cred.group(1), count=1, flags=re.I)
        tag = m.group(0).replace(cred.group(0), f' data-credito="{resto}"' if resto else '', 1)
        html = html[:m.start()] + tag + html[m.end():]
        print(f'{slug}: vuelve a la foto sin espejar')
    open(INDEX, 'w', encoding='utf-8', newline='\n').write(html)


def instalar_oficial(lista):
    """LISTA.tsv: slug, vista, archivo_local, url_imagen, pagina_donde_aparece, marca_credito
    y, opcional, nota (con encabezado). Fotos de los sitios oficiales argentinos de la marca o del importador,
    autorizadas por el usuario el 2026-10-06 con la marca como crédito. Se escalan a 900 px
    sin recorte (son cabinas o baúles) y se anotan en fotos-fuentes.tsv con la URL de la
    imagen y la página donde aparece. Una vista que el auto ya tiene se saltea."""
    import csv, tempfile
    html = leer_index()
    est = estado(html)
    cambios, saltadas = {}, 0
    tmp = tempfile.mkdtemp()
    for r in csv.DictReader(open(lista, encoding='utf-8'), delimiter='\t'):
        slug, v = r['slug'], r['vista']
        if v not in CLAVES: sys.exit(f'{slug}: vista desconocida {v!r}')
        fotos = cambios.setdefault(slug, [dict(f) for f in est[slug]])
        if any(f['vista'] == v for f in fotos): saltadas += 1; continue
        if not r['url_imagen'].startswith('https://') or not r['pagina_donde_aparece'].startswith('https://'):
            sys.exit(f'{slug}/{v}: la imagen y la página tienen que ser https')
        destino = os.path.join(tmp, f'{slug}-{v}.jpg')
        if not imagen(r['archivo_local'], destino, 62, lado=900): sys.exit(f'no se pudo procesar {r["archivo_local"]}')
        marca = r['marca_credito'].strip()
        # Columna opcional `nota`: lo que el que mira la foto tiene que saber, como «imagen generada
        # con IA» (2026-11-05: valen si las publica el sitio oficial argentino, pero se dice).
        nota = (r.get('nota') or '').strip()
        fotos.append({'archivo': None, 'origen': destino, 'vista': v,
                      'cred': f'Foto: {marca} · {LICENCIA_OFICIAL} · sitio oficial' + (f' · {nota}' if nota else ''),
                      'fila': ['', v, r['url_imagen'], LICENCIA_OFICIAL, marca, r['pagina_donde_aparece']]})
    cambios = {k: f for k, f in cambios.items() if len(f) != len(est[k])}
    escribir(html, cambios)
    print(f'{sum(len(f) - len(est[k]) for k, f in cambios.items())} fotos en {len(cambios)} autos; {saltadas} vistas que ya tenían')


def _huella(im):
    """Huella de 64 bits (promedio de grises 8x8): dos fotos casi iguales dan huellas cercanas."""
    from PIL import Image
    g = im.convert('L').resize((8, 8), Image.LANCZOS)
    px = list(g.tobytes()); m = sum(px) / 64
    return sum(1 << i for i, v in enumerate(px) if v > m)


def galeria_hoja(slug):
    """Después de `node herramientas-galeria.js SLUG URL...`: descarta las imágenes chicas (lado
    menor de 400 px), las tiras de banner (más de 3 a 1) y las repetidas (entre sí y contra las
    fotos ya instaladas del auto), y arma hoja.jpg con un número sobre cada una para MIRARLAS.
    Escribe hoja.tsv (n, ancho, alto, url_imagen, pagina). Ninguna se instala sola: se elige
    vista por vista y se pasa a instalar-oficial."""
    import csv
    from PIL import Image, ImageDraw, ImageOps
    d = os.path.join(CAND, 'oficial', slug)
    filas = list(csv.DictReader(open(os.path.join(d, 'candidatas.tsv'), encoding='utf-8'), delimiter='\t'))
    vistas = [_huella(Image.open(os.path.join(FOTOS, a))) for a in os.listdir(FOTOS)
              if re.fullmatch(re.escape(slug) + r'-\d+\.jpg', a)]
    rechazadas = {c[1] for c in filas_tsv(DESCARTADAS_OFICIAL) if len(c) > 1 and c[0] == slug}
    quedan, motivos = [], {}
    for r in filas:
        if r['url_imagen'] in rechazadas: motivos[r['n']] = 'descartada antes'; continue
        ruta = next((os.path.join(d, a) for a in os.listdir(d) if a.startswith(r['n'] + '.')), None)
        try: im = ImageOps.exif_transpose(Image.open(ruta)); im.load()
        except Exception: motivos[r['n']] = 'no abre'; continue
        w, h = im.size
        if min(w, h) < 400: motivos[r['n']] = f'chica ({w}x{h})'; continue
        if max(w, h) / min(w, h) > 3: motivos[r['n']] = f'banner ({w}x{h})'; continue
        hu = _huella(im)
        if any(bin(hu ^ x).count('1') <= 6 for x in vistas): motivos[r['n']] = 'repetida'; continue
        vistas.append(hu)
        quedan.append((r, ruta, im))
    with open(os.path.join(d, 'hoja.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('n\tancho\talto\turl_imagen\tpagina\n')
        for r, ruta, im in quedan: f.write(f"{r['n']}\t{im.size[0]}\t{im.size[1]}\t{r['url_imagen']}\t{r['pagina']}\n")
    if quedan:
        col, ancho, alto = 4, 420, 280
        hoja = Image.new('RGB', (col * ancho, ((len(quedan) + col - 1) // col) * (alto + 26)), 'white')
        dib = ImageDraw.Draw(hoja)
        for k, (r, ruta, im) in enumerate(quedan):
            t = im.convert('RGB'); t.thumbnail((ancho - 8, alto - 8))
            x, y = (k % col) * ancho, (k // col) * (alto + 26)
            hoja.paste(t, (x + 4, y + 4))
            dib.text((x + 6, y + alto + 4), f"{r['n']}  {im.size[0]}x{im.size[1]}  {os.path.basename(r['url_imagen'])[:38]}", fill='black')
        hoja.save(os.path.join(d, 'hoja.jpg'), quality=80)
    print(f'{slug}: {len(quedan)} para mirar de {len(filas)} ({len(motivos)} fuera: '
          + ', '.join(sorted({m.split(' ')[0] for m in motivos.values()})) + ')')


def descartar_oficial(slug, n, motivo):
    """Anota en fotos-oficiales-descartadas.tsv por qué una imagen de la galería oficial no va
    (2026-11-05: antes solo se anotaban los rechazos de Commons y no se sabía por qué el DFSK E5
    Plus tenía 2 fotos). galeria-hoja no la vuelve a mostrar."""
    import csv
    hoja = {r['n']: r for r in csv.DictReader(open(os.path.join(CAND, 'oficial', slug, 'hoja.tsv'), encoding='utf-8'), delimiter='\t')}
    if n not in hoja: sys.exit(f'{slug}: {n} no está en la hoja')
    nuevo = not os.path.exists(DESCARTADAS_OFICIAL)
    with open(DESCARTADAS_OFICIAL, 'a', encoding='utf-8', newline='\n') as f:
        if nuevo:
            f.write('# Imágenes de las galerías oficiales que se miraron y NO van (herramientas-fotos.py descartar-oficial).\n'
                    '# auto <TAB> url de la imagen <TAB> página <TAB> motivo <TAB> fecha\n')
        f.write('\t'.join([slug, hoja[n]['url_imagen'], hoja[n]['pagina'], motivo.replace('\t', ' '), date.today().isoformat()]) + '\n')
    print(f'descartada {slug} {n}: {motivo}')


def descartar(cid, motivo):
    cands = candidatas()
    if cid not in cands: sys.exit(f'{cid}: no es una candidata de esta corrida')
    nuevo = not os.path.exists(DESCARTADAS)
    with open(DESCARTADAS, 'a', encoding='utf-8', newline='\n') as f:
        if nuevo:
            f.write('# Fotos de Commons que se miraron y NO sirven. "buscar" no las vuelve a proponer.\n'
                    '# archivo en Commons <TAB> auto <TAB> motivo <TAB> fecha\n')
        f.write('\t'.join([cands[cid][3], cands[cid][1], motivo.replace('\t', ' '), date.today().isoformat()]) + '\n')
    print(f'descartada {cid}: {motivo}')


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['buscar']: buscar(set(a[1:]))
    elif a[:1] == ['instalar'] and len(a) > 1: instalar(a[1:])
    elif a[:1] == ['reorganizar'] and len(a) == 2: reorganizar(a[1])
    elif a[:1] == ['portada'] and len(a) >= 4: portada(a[1], a[2:])
    elif a[:1] == ['espejar'] and len(a) > 1: espejar(a[1:])
    elif a[:1] == ['letras'] and len(a) == 3: letras(a[1], a[2])
    elif a[:1] == ['desespejar'] and len(a) > 1: desespejar(a[1:])
    elif a[:1] == ['recortar'] and len(a) == 3: recortar(a[1], a[2])
    elif a[:1] == ['reponer'] and len(a) == 3: reponer(a[1], a[2])
    elif a[:1] == ['encuadrar'] and len(a) == 3: encuadrar(a[1], a[2])
    elif a[:1] == ['encuadrar'] and len(a) == 5 and a[3] == 'espejar': encuadrar(a[1], a[2], a[4])
    elif a[:1] == ['instalar-oficial'] and len(a) == 2: instalar_oficial(a[1])
    elif a[:1] == ['descartar'] and len(a) == 3: descartar(a[1], a[2])
    elif a[:1] == ['galeria-hoja'] and len(a) == 2: galeria_hoja(a[1])
    elif a[:1] == ['descartar-oficial'] and len(a) == 4: descartar_oficial(a[1], a[2], a[3])
    else: sys.exit(__doc__)
