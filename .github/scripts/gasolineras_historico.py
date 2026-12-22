#!/usr/bin/env python3
"""Gasofa: histórico diario de precios y «mejor día para repostar».

1. Guarda una foto diaria de los precios en gasolineras/hist/AAAA-MM-DD.json
   (a partir de gasolineras/data/*.json, que actualiza el workflow de precios).
2. Rellena los días que falten de las últimas semanas con el histórico
   oficial del Ministerio (EstacionesTerrestresHist).
3. Calcula, para cada gasolinera y combustible, cuánto se desvía de media el
   precio de cada día de la semana respecto a su semana, y lo escribe en
   gasolineras/data/dia/NN.json para que lo lea la app.
"""
import glob
import json
import os
import time
import urllib.request
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

ROOT = "gasolineras"
DATA = f"{ROOT}/data"
HIST = f"{ROOT}/hist"
DIA = f"{DATA}/dia"
DIAS = int(os.environ.get("DIAS", "56"))                  # ventana de análisis (8 semanas)
MAX_BACKFILL = int(os.environ.get("MAX_BACKFILL", "60"))  # días como máximo a rellenar por ejecución
MAX_MINUTOS = float(os.environ.get("MAX_MINUTOS", "40"))  # tiempo máximo rellenando por ejecución
MAX_RETRASO = 3                                           # días sin datos nuevos antes de avisar
MIN_MUESTRAS = 3                                          # semanas mínimas por día de la semana
TZ = ZoneInfo("Europe/Madrid")

F = ["Precio Gasolina 95 E5", "Precio Gasolina 98 E5", "Precio Gasoleo A",
     "Precio Gasoleo Premium", "Precio Gases licuados del petróleo"]
BASES = [
    "https://energia.serviciosmin.gob.es/ServiciosRestCarburantes/PreciosCarburantes/EstacionesTerrestresHist/FiltroProvincia/",
    "https://sedeaplicaciones.minetur.gob.es/ServiciosRESTCarburantes/PreciosCarburantes/EstacionesTerrestresHist/FiltroProvincia/",
]
H = {"Accept": "application/json", "Accept-Language": "es-ES,es;q=0.9",
     "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"}
FORMATOS = ["%d-%m-%Y", "%Y-%m-%d"]  # formato de {FECHA}; se detecta con la primera respuesta válida


def mil(v):
    """Precio en milésimas de euro (int), 0 si no hay."""
    try:
        x = float(str(v or "").replace(",", "."))
        return round(x * 1000) if x > 0 else 0
    except ValueError:
        return 0


def num(v):
    """Igual que String(numero) en JavaScript, para que las claves lat,lon coincidan con la app."""
    s = repr(float(v))
    return s[:-2] if s.endswith(".0") else s


def hoy():
    return datetime.now(TZ).date()


def ruta(d):
    return f"{HIST}/{d.isoformat()}.json"


def guardar(d, precios):
    os.makedirs(HIST, exist_ok=True)
    with open(ruta(d), "w", encoding="utf-8") as f:
        json.dump(precios, f, separators=(",", ":"))
    print("Guardado", d, len(precios), "gasolineras")


# ---------- 1. Foto de hoy ----------
def foto_de_hoy():
    try:
        meta = json.load(open(f"{DATA}/meta.json", encoding="utf-8"))
        fd = datetime.strptime(meta["fecha"][:10], "%d/%m/%Y").date()
    except Exception as e:
        print("Sin meta.json válido:", e)
        return
    if fd != hoy():
        print("Los precios no son de hoy (", fd, "): no se guarda foto")
        return
    if os.path.exists(ruta(fd)) or not 12 <= datetime.now(TZ).hour < 16:
        print("Foto de hoy ya guardada o fuera de la franja de mediodía")
        return
    precios = {}
    for fn in glob.glob(f"{DATA}/[0-9][0-9].json"):
        for r in json.load(open(fn, encoding="utf-8")).get("e", []):
            if len(r) > 11 and r[11]:
                p = [mil(x) for x in r[6:11]]
                if any(p):
                    precios[str(r[11])] = p
    if len(precios) > 5000:
        guardar(fd, precios)
    else:
        print("Foto incompleta (", len(precios), "): no se guarda")


# ---------- 2. Rellenar huecos con el histórico del Ministerio ----------
formato = None


def pedir(d, pid):
    global formato
    for fmt in ([formato] if formato else FORMATOS):
        url_fecha = d.strftime(fmt)
        for intento in range(2):
            for base in BASES:
                try:
                    req = urllib.request.Request(f"{base}{url_fecha}/{pid}", headers=H)
                    with urllib.request.urlopen(req, timeout=90) as r:
                        j = json.loads(r.read().decode("utf-8-sig"))
                    lista = j.get("ListaEESSPrecio") or []
                    if lista:
                        formato = fmt
                        return lista
                except Exception as e:
                    print("Fallo", d, pid, base.split("/")[2], repr(e)[:120])
            time.sleep(3 * (intento + 1))
    return None


def rellenar():
    faltan = [hoy() - timedelta(days=i) for i in range(1, DIAS + 4)]
    faltan = [d for d in faltan if not os.path.exists(ruta(d))][:MAX_BACKFILL]
    print("Días a rellenar:", len(faltan))
    inicio = time.time()
    for n, d in enumerate(faltan):
        if time.time() - inicio > MAX_MINUTOS * 60:
            print("Tiempo agotado: el resto se rellena en la próxima ejecución")
            return
        precios, ok = {}, 0
        for i in range(1, 53):
            lista = pedir(d, str(i).zfill(2))
            if lista is None:
                if n == 0 and i == 1 and formato is None:
                    print("El histórico del Ministerio no responde: se sigue solo con las fotos diarias")
                    return
                continue
            ok += 1
            for e in lista:
                p = [mil(e.get(f)) for f in F]
                if e.get("IDEESS") and any(p):
                    precios[str(e["IDEESS"])] = p
            time.sleep(0.3)
        if ok >= 45:
            guardar(d, precios)
        else:
            print("Día", d, "incompleto (", ok, "provincias): se reintentará")


def ultimo_dia():
    """Último día con datos guardados, o None si no hay histórico."""
    dias = []
    for fn in glob.glob(f"{HIST}/*.json"):
        try:
            dias.append(date.fromisoformat(os.path.basename(fn)[:10]))
        except ValueError:
            pass
    return max(dias, default=None)


def purgar():
    # Se cuenta desde el último día con datos, no desde hoy: si dejan de entrar
    # precios nuevos, el histórico se conserva en vez de vaciarse día a día.
    ultimo = ultimo_dia()
    if ultimo is None:
        return
    limite = ultimo - timedelta(days=DIAS + 3)
    for fn in glob.glob(f"{HIST}/*.json"):
        try:
            if date.fromisoformat(os.path.basename(fn)[:10]) < limite:
                os.remove(fn)
        except ValueError:
            pass


# ---------- 3. Patrón por día de la semana ----------
def patron(serie):
    """serie: {date: milésimas}. Devuelve 7 desviaciones medias (L..D) en milésimas, o None."""
    devs = [[] for _ in range(7)]
    for d, p in serie.items():
        ventana = [serie.get(d + timedelta(days=k)) for k in range(-3, 4)]
        vals = [v for v in ventana if v]
        if len(vals) < 6:  # semana centrada en el día, con como mucho un hueco
            continue
        devs[d.weekday()].append(p - sum(vals) / len(vals))
    if any(len(x) < MIN_MUESTRAS for x in devs):
        return None
    media = [sum(x) / len(x) for x in devs]
    c = sum(media) / 7
    return [round(m - c, 1) for m in media]


def calcular():
    desde = (ultimo_dia() or hoy()) - timedelta(days=DIAS)
    dias = {}
    for fn in sorted(glob.glob(f"{HIST}/*.json")):
        try:
            d = date.fromisoformat(os.path.basename(fn)[:10])
        except ValueError:
            continue
        if d >= desde:
            dias[d] = json.load(open(fn, encoding="utf-8"))
    semanas = len(dias) // 7
    print("Días en el histórico:", len(dias))
    os.makedirs(DIA, exist_ok=True)
    total = 0
    for fn in sorted(glob.glob(f"{DATA}/[0-9][0-9].json")):
        out = {}
        for r in json.load(open(fn, encoding="utf-8")).get("e", []):
            if len(r) <= 11 or not r[11]:
                continue
            i = str(r[11])
            v = []
            for f in range(5):
                serie = {d: ps[i][f] for d, ps in dias.items() if i in ps and ps[i][f]}
                v.append(patron(serie))
            if any(v):
                out[f"{num(r[4])},{num(r[5])}"] = v
        total += len(out)
        with open(f"{DIA}/{os.path.basename(fn)}", "w", encoding="utf-8") as f:
            json.dump({"sem": semanas, "e": out}, f, separators=(",", ":"))
    print("Patrón calculado para", total, "gasolineras,", semanas, "semanas")


# ---------- 4. Vigilancia ----------
def comprobar():
    """Falla (workflow en rojo) si el histórico lleva demasiados días sin datos nuevos."""
    ultimo = ultimo_dia()
    if ultimo is None or (hoy() - ultimo).days > MAX_RETRASO:
        raise SystemExit(f"El histórico no recibe datos nuevos: el último día guardado es {ultimo}")
    print("Histórico al día:", ultimo)


if __name__ == "__main__":
    import sys
    paso = sys.argv[1] if len(sys.argv) > 1 else "todo"
    if paso in ("recoger", "todo"):
        foto_de_hoy()
        rellenar()
        purgar()
    if paso in ("calcular", "todo"):
        calcular()
    if paso == "comprobar":
        comprobar()
