'use strict';
// Gate 0: run the production pkjs weather code against live Open-Meteo.
const weather = require('../../watchface/src/pkjs/weather');
const places = [['Seattle', 47.61, -122.33], ['London', 51.51, -0.13], ...JSON.parse(process.argv[2] || '[]')];
(async () => {
  const out = [];
  for (const [name, lat, lon] of places) {
    const url = weather.weatherUrl(lat, lon);
    const res = await fetch(url);
    const raw = await res.json();
    const now = Math.floor(Date.now() / 1000);
    const message = weather.weatherMessage(raw, now);
    out.push({name, lat, lon, url, status: res.status, now, raw, message});
  }
  process.stdout.write(JSON.stringify(out));
})();
