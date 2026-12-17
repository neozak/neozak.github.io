#!/usr/bin/env python3
"""Gasofa: descarga los precios actuales del Ministerio a gasolineras/data/NN.json.

Primero intenta la lista nacional (una sola petición para toda España) y, si
no llega, pide las provincias una a una. Todo con un tiempo máximo total, para
que el workflow nunca se quede colgado: lo que se descargue se guarda y lo que
no, conserva el fichero anterior.
"""
import json
import os
import time
import urllib.request

HOSTS = [
    "https://sedeaplicaciones.minetur.gob.es/ServiciosRESTCarburantes/PreciosCarburantes/EstacionesTerrestres/",
    "https://energia.serviciosmin.gob.es/ServiciosRestCarburantes/PreciosCarburantes/EstacionesTerrestres/",
]
H = {"Accept": "application/json", "Accept-Language": "es-ES,es;q=0.9",
     "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"}
F = ["Precio Gasolina 95 E5", "Precio Gasolina 98 E5", "Precio Gasoleo A",
     "Precio Gasoleo Premium", "Precio Gases licuados del petróleo"]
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
    if not rows:
        return 0
    with open(f"{OUT}/{pid}.json", "w", encoding="utf-8") as f:
        json.dump({"fecha": fecha, "e": rows}, f, ensure_ascii=False, separators=(",", ":"))
    print(pid, len(rows))
    return len(rows)


def main():
    os.makedirs(OUT, exist_ok=True)
    pids = [str(i).zfill(2) for i in range(1, 53)]
    hechas = {}   # pid -> nº de gasolineras
    fecha = ""

    # 1) Lista nacional: una sola petición grande.
    d = get("", timeout=180)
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

    # 2) Provincias que falten, una a una, mientras quede tiempo y algún servidor vivo.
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
    print("OK", fecha, len(hechas), "provincias actualizadas,", total, "gasolineras publicadas")


if __name__ == "__main__":
    main()
