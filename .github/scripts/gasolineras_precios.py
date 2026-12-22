#!/usr/bin/env python3
"""Gasofa: descarga los precios actuales del Ministerio a gasolineras/data/NN.json.

Fuente principal: el Geoportal de Gasolineras, la web oficial del Ministerio
(una petición por combustible para toda España). Desde diciembre de 2026 la API
REST no responde a GitHub, así que queda de reserva: primero la lista nacional
y, si no llega, las provincias una a una. Todo con un tiempo máximo total; lo
que no se pueda descargar conserva el fichero anterior.
"""
import collections
import json
import math
import os
import time
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

HOSTS = [
    "https://sedeaplicaciones.minetur.gob.es/ServiciosRESTCarburantes/PreciosCarburantes/EstacionesTerrestres/",
    "https://energia.serviciosmin.gob.es/ServiciosRestCarburantes/PreciosCarburantes/EstacionesTerrestres/",
]
H = {"Accept": "application/json", "Accept-Language": "es-ES,es;q=0.9",
     "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"}
F = ["Precio Gasolina 95 E5", "Precio Gasolina 98 E5", "Precio Gasoleo A",
     "Precio Gasoleo Premium", "Precio Gases licuados del petróleo"]
GEOPORTAL = "https://geoportalgasolineras.es/geoportal/rest/busquedaEstaciones"
PRODUCTOS = [1, 3, 4, 5, 17]   # ids del Geoportal, en el mismo orden que F
MIN_ESTACIONES = 9000          # por debajo, la respuesta del Geoportal se da por incompleta
MIN_COBERTURA = 0.97           # parte de los precios ya publicados que debe traer cada combustible
ESPERA_GEOPORTAL = 15 * 60     # el Geoportal da listas recortadas mientras recarga: se espera hasta esto
OUT = "gasolineras/data"
MAX_MINUTOS = float(os.environ.get("MAX_MINUTOS", "12"))   # tiempo total de descarga
FIN = time.monotonic() + MAX_MINUTOS * 60
fallos = {h: 0 for h in HOSTS}                              # fallos seguidos por servidor


def queda():
    return FIN - time.monotonic()


def get(ruta, timeout):
    """Prueba los servidores que siguen vivos; None si ninguno responde."""
    for base in sorted(HOSTS, key=lambda h: fallos[h]):
        if fallos[base] >= 4 or queda() < 10:
            continue
        try:
            req = urllib.request.Request(base + ruta, headers=H)
            with urllib.request.urlopen(req, timeout=min(timeout, queda())) as r:
                d = json.loads(r.read().decode("utf-8-sig"))
            if d.get("ListaEESSPrecio"):
                fallos[base] = 0
                return d
            print("Respuesta vacía", ruta or "(nacional)", base.split("/")[2])
        except Exception as e:
            print("Fallo", ruta or "(nacional)", base.split("/")[2], repr(e))
        fallos[base] += 1
    return None


def n(s):
    try:
        v = float(str(s or "").replace(",", "."))
        return v if v > 0 else None
    except ValueError:
        return None


def c(s):
    try:
        return float(str(s or "").replace(",", "."))
    except ValueError:
        return None


def fila(e):
    lat, lon = c(e.get("Latitud")), c(e.get("Longitud (WGS84)"))
    if lat is None or lon is None:
        return None
    return [e.get("Rótulo", ""), e.get("Dirección", ""), e.get("Localidad") or e.get("Municipio", ""),
            e.get("Horario", ""), round(lat, 5), round(lon, 5)] + [n(e.get(f)) for f in F] + [e.get("IDEESS")]


def guardar(pid, fecha, lista):
    rows = [r for r in map(fila, lista) if r]
    return escribir(pid, fecha, rows) if rows else 0


def escribir(pid, fecha, rows):
    with open(f"{OUT}/{pid}.json", "w", encoding="utf-8") as f:
        json.dump({"fecha": fecha, "e": rows}, f, ensure_ascii=False, separators=(",", ":"))
    print(pid, len(rows))
    return len(rows)


def pedir_geoportal(producto, minimo, limite):
    """Precios de un combustible. Si la lista viene recortada o hay error, espera y repite."""
    filtro = {"tipoEstacion": "EESS", "idProvincia": None, "idMunicipio": None, "idProducto": producto,
              "rotulo": "", "eessEconomicas": False, "conPlanesDescuento": False, "horarioInicial": None,
              "horarioFinal": None, "calle": "", "numero": "", "codPostal": "", "tipoVenta": None,
              "tipoServicio": None, "idOperador": None, "nombrePlan": "", "idTipoDestinatario": None}
    while True:
        try:
            req = urllib.request.Request(GEOPORTAL, data=json.dumps(filtro).encode(), headers={
                "Accept": "application/json", "Content-Type": "application/json",
                "User-Agent": "Gasofa/1.0 (+https://neozak.github.io/gasolineras/)"})
            with urllib.request.urlopen(req, timeout=60) as r:
                lista = json.loads(r.read().decode("utf-8-sig")).get("estaciones") or []
            print("Geoportal: producto", producto, len(lista), "precios (mínimo", str(minimo) + ")")
            if lista and len(lista) >= minimo:
                return lista
        except Exception as e:
            print("Fallo Geoportal, producto", producto, repr(e))
        if time.monotonic() + 60 > limite:
            return None
        time.sleep(60)


def publicados(pids):
    """Cuántos precios de cada combustible hay ahora publicados."""
    total = [0] * len(F)
    for pid in pids:
        try:
            with open(f"{OUT}/{pid}.json", encoding="utf-8") as f:
                for r in json.load(f)["e"]:
                    for k in range(len(F)):
                        total[k] += bool(r[6 + k])
        except (OSError, ValueError, KeyError, IndexError):
            pass
    return total


def provincias_conocidas(pids):
    """IDEESS -> provincia según los ficheros ya publicados."""
    d = {}
    for pid in pids:
        try:
            with open(f"{OUT}/{pid}.json", encoding="utf-8") as f:
                d.update({str(r[11]): pid for r in json.load(f)["e"] if len(r) > 11})
        except (OSError, ValueError, KeyError):
            pass
    return d


def geoportal(pids):
    """{provincia: filas} con toda España, o None. Exige los 5 combustibles: con uno
    menos desaparecerían de la app los precios de ese combustible."""
    est, limite = {}, time.monotonic() + ESPERA_GEOPORTAL
    minimos = [int(t * MIN_COBERTURA) for t in publicados(pids)]
    for k, producto in enumerate(PRODUCTOS):
        lista = pedir_geoportal(producto, minimos[k], limite)
        if not lista:
            return None
        for x in lista:
            e = x.get("estacion") or {}
            if e.get("id") is None or e.get("tipoVenta") == "R":  # R: venta solo a socios
                continue
            est.setdefault(str(e["id"]), (e, [None] * len(F)))[1][k] = n(x.get("precio"))
        time.sleep(0.5)
    conocidas, por_prov = provincias_conocidas(pids), collections.defaultdict(list)
    for i, (e, precios) in est.items():
        lat, lon = c(e.get("coordenadaY_dec")), c(e.get("coordenadaX_dec"))
        pid = conocidas.get(i) or str(e.get("codPostal") or "").strip().zfill(5)[:2]
        if not lat or not lon or pid not in pids:
            continue
        t = lambda k: str(e.get(k) or "").strip()
        por_prov[pid].append([t("rotulo"), t("direccion"), t("localidad") or t("municipio"), t("horario"),
                              round(lat, 5), round(lon, 5)] + precios + [i])
    total = sum(map(len, por_prov.values()))
    if total < MIN_ESTACIONES or len(por_prov) < len(pids):
        print("Geoportal incompleto:", total, "gasolineras,", len(por_prov), "provincias")
        return None
    return por_prov


def zonas(pids):
    """zonas.json: celdas de 0,25 grados donde cada provincia tiene gasolineras.
    La app lo usa para saber qué provincias cargar alrededor de un punto."""
    z = {}
    for pid in pids:
        try:
            with open(f"{OUT}/{pid}.json", encoding="utf-8") as f:
                celdas = {(math.floor(r[4] * 4), math.floor(r[5] * 4)) for r in json.load(f)["e"]}
        except (OSError, ValueError, KeyError):
            continue
        z[str(int(pid))] = sorted(map(list, celdas))
    with open(f"{OUT}/zonas.json", "w", encoding="utf-8") as f:
        json.dump(z, f, separators=(",", ":"))


def main():
    global FIN
    os.makedirs(OUT, exist_ok=True)
    pids = [str(i).zfill(2) for i in range(1, 53)]
    hechas = {}   # pid -> nº de gasolineras
    fecha = ""

    # 1) Geoportal: toda España, con la hora de la descarga.
    g = geoportal(pids)
    if g:
        fecha = datetime.now(ZoneInfo("Europe/Madrid")).strftime("%d/%m/%Y %H:%M:%S")
        for pid in pids:
            hechas[pid] = escribir(pid, fecha, sorted(g[pid], key=lambda r: (r[2], r[0], r[11])))

    # 2) Reserva, API REST. Lista nacional: una sola petición grande.
    FIN = time.monotonic() + MAX_MINUTOS * 60
    d = None if g else get("", timeout=180)
    if d:
        fecha = d.get("Fecha", "")
        por_prov = {}
        for e in d["ListaEESSPrecio"]:
            por_prov.setdefault(str(e.get("IDProvincia", "")).zfill(2), []).append(e)
        for pid in pids:
            if por_prov.get(pid):
                k = guardar(pid, fecha, por_prov[pid])
                if k:
                    hechas[pid] = k

    # 3) Provincias que falten, una a una, mientras quede tiempo y algún servidor vivo.
    for pid in pids:
        if pid in hechas:
            continue
        if queda() < 10 or all(v >= 4 for v in fallos.values()):
            print("Sin tiempo o sin servidores: se paran las descargas")
            break
        d = get("FiltroProvincia/" + pid, timeout=60)
        if not d:
            print("Sin datos para", pid, "- se mantiene el fichero anterior")
            continue
        fecha = d.get("Fecha", fecha)
        k = guardar(pid, d.get("Fecha", ""), d["ListaEESSPrecio"])
        if k:
            hechas[pid] = k
        time.sleep(0.5)

    if not hechas:
        raise SystemExit("El Ministerio no responde: no se pudieron descargar los precios")

    # meta.json describe todo lo publicado (las provincias no actualizadas conservan su fichero).
    total, prov = 0, 0
    for pid in pids:
        try:
            with open(f"{OUT}/{pid}.json", encoding="utf-8") as f:
                total += len(json.load(f)["e"])
            prov += 1
        except (OSError, ValueError, KeyError):
            pass
    with open(f"{OUT}/meta.json", "w", encoding="utf-8") as f:
        json.dump({"fecha": fecha, "provincias": prov, "total": total}, f)
    zonas(pids)
    print("OK", fecha, len(hechas), "provincias actualizadas,", total, "gasolineras publicadas")


if __name__ == "__main__":
    main()
