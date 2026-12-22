# gasofa-precios

Función de Vercel (región Fráncfort) que lee los precios oficiales de carburantes del Ministerio para [Gasofa](https://neozak.github.io/gasolineras/).

- `/` — prueba: indica si el Ministerio responde desde esta región.
- `/api/precios/NN` — precios de una provincia (01 a 52), con caché de 30 minutos.
