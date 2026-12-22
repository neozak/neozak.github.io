import json,time,urllib.request,collections,glob
U="https://geoportalgasolineras.es/geoportal/rest/busquedaEstaciones"
def f(prov,prod,tv=None):
    b={"tipoEstacion":"EESS","idProvincia":prov,"idMunicipio":None,"idProducto":prod,"rotulo":"","eessEconomicas":False,"conPlanesDescuento":False,"horarioInicial":None,"horarioFinal":None,"calle":"","numero":"","codPostal":"","tipoVenta":tv,"tipoServicio":None,"idOperador":None,"nombrePlan":"","idTipoDestinatario":None}
    r=urllib.request.Request(U,data=json.dumps(b).encode(),headers={"Accept":"application/json","Content-Type":"application/json","User-Agent":"Gasofa/1.0 (+https://neozak.github.io/gasolineras/)"})
    return json.loads(urllib.request.urlopen(r,timeout=90).read())["estaciones"]
A={}
for fn in glob.glob("gasolineras/data/[0-9][0-9].json"):
    for r in json.load(open(fn))["e"]:A[str(r[11])]=r
for prod in (1,1,1,4):
    l=f(None,prod);print("nacional",prod,len(l),"unicas",len({x["estacion"]["id"] for x in l}),collections.Counter(x["estacion"]["tipoVenta"] for x in l),"nuevas",sum(str(x["estacion"]["id"]) not in A for x in l),"R ya publicadas",sum(x["estacion"]["tipoVenta"]=="R" and str(x["estacion"]["id"]) in A for x in l));time.sleep(2)
    if prod==1:print(" 28 nacional",sum((x["estacion"]["codPostal"] or "")[:2]=="28" for x in l))
for tv in (None,"P","R"):print("28 tv",tv,len(f("28",1,tv)));time.sleep(1)
R=[x for x in f(None,1) if x["estacion"]["tipoVenta"]=="R"]
for x in R[:6]:print({k:x["estacion"][k] for k in("rotulo","operador","tipoVenta","localidad","fechaPvp")},x["precio"])
print("fechas",sorted(collections.Counter(x["estacion"]["fechaPvp"][-4:] for x in l).items()))
