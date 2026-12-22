// Acceso al servicio de precios del Ministerio y conversión al formato de Gasofa.
export const SERVIDORES = [
  'https://energia.serviciosmin.gob.es/ServiciosRestCarburantes/PreciosCarburantes/',
  'https://sedeaplicaciones.minetur.gob.es/ServiciosRESTCarburantes/PreciosCarburantes/',
];
const CABECERAS = { Accept: 'application/json', 'Accept-Language': 'es-ES,es;q=0.9', 'User-Agent': 'Gasofa/1.0 (+https://neozak.github.io/gasolineras/)' };
const COMBUSTIBLES = ['Precio Gasolina 95 E5', 'Precio Gasolina 98 E5', 'Precio Gasoleo A', 'Precio Gasoleo Premium', 'Precio Gases licuados del petróleo'];

const numero = s => {
  const t = String(s ?? '').trim().replace(',', '.');
  const v = t ? Number(t) : NaN;
  return Number.isFinite(v) ? v : null;
};
const precio = s => { const v = numero(s); return v > 0 ? v : null; };

// Misma fila que genera gasolineras_precios.py:
// [rótulo, dirección, localidad, horario, lat, lon, 95, 98, diésel, diésel+, GLP, id]
export function fila(e) {
  const lat = numero(e['Latitud']), lon = numero(e['Longitud (WGS84)']);
  if (lat === null || lon === null) return null;
  return [e['Rótulo'] ?? '', e['Dirección'] ?? '', e['Localidad'] || e['Municipio'] || '', e['Horario'] ?? '',
    Number(lat.toFixed(5)), Number(lon.toFixed(5)), ...COMBUSTIBLES.map(c => precio(e[c])), e['IDEESS'] ?? null];
}

export async function pedir(servidor, ruta, ms = 25000) {
  const r = await fetch(servidor + ruta, { headers: CABECERAS, signal: AbortSignal.timeout(ms) });
  if (!r.ok) throw new Error('HTTP ' + r.status);
  const j = JSON.parse((await r.text()).replace(/^\uFEFF/, ''));
  if (!j.ListaEESSPrecio?.length) throw new Error('respuesta sin gasolineras');
  return j;
}

export async function provincia(pid) {
  let ultimo;
  for (const s of SERVIDORES) {
    try {
      const j = await pedir(s, 'EstacionesTerrestres/FiltroProvincia/' + pid);
      const e = j.ListaEESSPrecio.map(fila).filter(Boolean);
      if (e.length) return { fecha: j.Fecha, e };
      ultimo = new Error('ninguna gasolinera con coordenadas');
    } catch (err) { ultimo = err; }
  }
  throw ultimo;
}
