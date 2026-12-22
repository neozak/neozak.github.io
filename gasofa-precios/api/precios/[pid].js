// GET /api/precios/17 → precios actuales de una provincia, en el formato de Gasofa.
// Solo admite los 52 códigos de provincia: no es un proxy abierto.
import { provincia } from '../../lib/ministerio.js';

export default async function handler(req, res) {
  res.setHeader('Access-Control-Allow-Origin', 'https://neozak.github.io');
  res.setHeader('Cache-Control', 'no-store');
  if (req.method !== 'GET' && req.method !== 'HEAD') return res.status(405).json({ error: 'Solo GET' });
  const pid = String(req.query.pid);
  if (!/^(0[1-9]|[1-4]\d|5[0-2])$/.test(pid)) return res.status(404).json({ error: 'Provincia no válida (01 a 52)' });
  try {
    const datos = await provincia(pid);
    res.setHeader('Cache-Control', 'public, max-age=0, s-maxage=1800'); // 30 min en la red de Vercel
    return res.status(200).json(datos);
  } catch (e) {
    console.error('Provincia', pid, e);
    return res.status(502).json({ error: 'El Ministerio no responde' });
  }
}
