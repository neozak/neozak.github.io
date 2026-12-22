// Página de prueba: ¿responde el Ministerio desde esta región?
import { SERVIDORES, pedir } from '../lib/ministerio.js';

const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

export default async function handler(req, res) {
  const ayer = new Date(Date.now() - 864e5).toLocaleDateString('es-ES', { timeZone: 'Europe/Madrid', day: '2-digit', month: '2-digit', year: 'numeric' }).replaceAll('/', '-');
  const casos = SERVIDORES.flatMap(s => [
    ['Precios de hoy', s, 'EstacionesTerrestres/FiltroProvincia/17'],
    ['Histórico de ayer', s, `EstacionesTerrestresHist/FiltroProvincia/${ayer}/17`],
  ]);
  const filas = await Promise.all(casos.map(async ([que, s, ruta]) => {
    const t = Date.now();
    let ok = false, txt;
    try {
      const j = await pedir(s, ruta);
      ok = true; txt = `${j.ListaEESSPrecio.length} gasolineras · ${j.Fecha ?? 'sin fecha'}`;
    } catch (e) { txt = [e.name === 'TimeoutError' ? 'no contesta' : e.message, e.cause?.code].filter(Boolean).join(' · '); }
    return { que, host: s.split('/')[2], ok, txt, s: ((Date.now() - t) / 1000).toFixed(1).replace('.', ',') };
  }));
  const hoy = filas.some(f => f.ok && f.que === 'Precios de hoy');
  res.setHeader('Content-Type', 'text/html; charset=utf-8');
  res.setHeader('Cache-Control', 'public, max-age=0, s-maxage=60');
  res.status(200).send(`<!DOCTYPE html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><meta name="color-scheme" content="light dark"><title>Prueba de Gasofa</title>
<style>body{font:17px/1.4 -apple-system,system-ui,sans-serif;max-width:560px;margin:0 auto;padding:24px 16px}h1{font-size:26px;line-height:1.2}li{margin:0 0 14px}ul{padding:0;list-style:none}small{opacity:.7;overflow-wrap:anywhere}</style>
<h1>${hoy ? '✅ Funciona: el Ministerio responde' : '❌ El Ministerio no responde desde aquí'}</h1>
<p>Región de Vercel: <b>${esc(process.env.VERCEL_REGION ?? 'local')}</b> (Fráncfort es fra1) · provincia de prueba: Girona</p>
<ul>${filas.map(f => `<li>${f.ok ? '✅' : '❌'} <b>${f.que}</b>: ${esc(f.txt)}<br><small>${f.host} · ${f.s} s</small></li>`).join('')}</ul></html>`);
}
