import json,time,urllib.request,datetime
U="https://geoportalgasolineras.es/geoportal/rest/busquedaEstaciones"
def f(prov,prod,tv=None):
    b={"tipoEstacion":"EESS","idProvincia":prov,"idMunicipio":None,"idProducto":prod,"rotulo":"","eessEconomicas":False,"conPlanesDescuento":False,"horarioInicial":None,"horarioFinal":None,"calle":"","numero":"","codPostal":"","tipoVenta":tv,"tipoServicio":None,"idOperador":None,"nombrePlan":"","idTipoDestinatario":None}
    r=urllib.request.Request(U,data=json.dumps(b).encode(),headers={"Accept":"application/json","Content-Type":"application/json","User-Agent":"Gasofa/1.0 (+https://neozak.github.io/gasolineras/)"})
    try:
        with urllib.request.urlopen(r,timeout=90) as x:return json.loads(x.read())["estaciones"],x.headers.get("Set-Cookie","")[:60]
    except Exception as e:print("err",e);return [],""
for k in range(12):
    l,c=f(None,1);i={x["estacion"]["id"] for x in l};p=[x for x in l if x["estacion"]["id"]==2081]
    b,_=f("08",1);ib={x["estacion"]["id"] for x in b}
    print("R",datetime.datetime.now(datetime.timezone.utc).strftime("%H:%M:%S"),"n",len(l),"id<1000:",sum(z<1000 for z in i),"P/R",sum(x["estacion"]["tipoVenta"]=="P" for x in l),"| 08 prov",len(b),"en nacional",len(ib&i),"| 2081",[(x["precio"],x["estacion"]["fechaPvp"],x["estacion"]["horaPvp"]) for x in p],c,flush=True)
    time.sleep(40)
