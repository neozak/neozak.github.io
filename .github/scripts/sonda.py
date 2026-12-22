import json,time,urllib.request
B="https://geoportalgasolineras.es/geoportal/rest/"
def q(ruta,body=None):
    t=time.time()
    try:
        r=urllib.request.Request(B+ruta,data=json.dumps(body).encode() if body is not None else None,headers={"Accept":"application/json","Content-Type":"application/json","User-Agent":"Gasofa/1.0 (+https://neozak.github.io/gasolineras/)"})
        with urllib.request.urlopen(r,timeout=120) as x: b=x.read()
        print(f"OK {ruta} {len(b)} bytes {time.time()-t:.1f}s"); return json.loads(b)
    except Exception as e: print("FALLO",ruta,repr(e),f"{time.time()-t:.1f}s")
def f(prov,prod): return {"tipoEstacion":"EESS","idProvincia":prov,"idMunicipio":None,"idProducto":prod,"rotulo":"","eessEconomicas":False,"conPlanesDescuento":False,"horarioInicial":None,"horarioFinal":None,"calle":"","numero":"","codPostal":"","tipoVenta":None,"tipoServicio":None,"idOperador":None,"nombrePlan":"","idTipoDestinatario":None}
p=q("productosTerrestres"); print(json.dumps(p,ensure_ascii=False)[:2500])
for prov,prod in (("17",1),("17",3),("17",5),("17",17),(None,1)):
    j=q("busquedaEstaciones",f(prov,prod)); time.sleep(1)
    if j:
        l=j.get("estaciones") or []; print(prov,prod,"n",len(l),{k:v for k,v in j.items() if k!="estaciones"})
        if l: print(json.dumps(l[0],ensure_ascii=False)[:2500] if prod in(1,) else json.dumps({k:v for k,v in l[0].items() if k!="estacion"},ensure_ascii=False)[:600])
