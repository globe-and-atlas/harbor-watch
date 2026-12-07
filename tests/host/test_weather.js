'use strict';
// Node tests for Harbor's Open-Meteo parsing: node tests/host/test_weather.js
const assert = require('node:assert/strict');
const weather = require('../../watchface/src/pkjs/weather');

const NOW = 1764930120;              // 10:22 UTC-ish; only relative times matter
const HOUR = Math.ceil(NOW / 3600) * 3600;
function payload(options) {
  const o = options || {};
  const hours = Array.from({length: 10}, (_, i) => HOUR - 3600 + i * 3600);
  const quarter = Array.from({length: 28}, (_, i) => Math.floor(NOW / 900) * 900 + i * 900);
  return {
    current: {time: Math.floor(NOW / 900) * 900, temperature_2m: 12.2, weather_code: o.code === undefined ? 61 : o.code,
      is_day: 1, precipitation: o.currentRain === undefined ? 0.4 : o.currentRain},
    hourly: {time: hours, temperature_2m: hours.map((_, i) => 12 + i), weather_code: o.hourCodes || hours.map(() => 3),
      is_day: hours.map((_, i) => (i < 8 ? 1 : 0)), precipitation: hours.map(() => 0)},
    minutely_15: o.noMinutely ? undefined : {time: quarter, precipitation: o.quarters || quarter.map(() => 0)}
  };
}

// Packing matches model.c (tenths * 16 + day * 8 + kind), including negatives.
assert.equal(weather.pack(12.2, true, 3), 122 * 16 + 8 + 3);
assert.equal(weather.pack(-4.5, false, 4), -45 * 16 + 4);

// Raining now, dry from the fifth quarter-hour: RAIN ENDS at that slot.
let p = payload({quarters: [1, 1, 1, 0.5, 0.05, 0, 0].concat(Array(21).fill(0))});
let m = weather.weatherMessage(p, NOW);
assert.equal(m.WX_RAIN, weather.ENDS);
assert.equal(m.WX_RAIN_AT, p.minutely_15.time[4]);
assert.equal(m.WX_HOUR_AT, HOUR);
assert.equal(m.WX_H0, weather.pack(13, true, 1));
assert.equal(m.WX_NOW, weather.pack(12.2, true, 3));
for (let i = 0; i < 8; i++) assert.ok(Number.isInteger(m['WX_H' + i]));

// A 15-minute pause is not an end (live Vancouver case): ends after the first 30-minute dry spell.
p = payload({quarters: [1, 1, 0, 1, 0, 0, 0].concat(Array(21).fill(0))});
m = weather.weatherMessage(p, NOW);
assert.equal(m.WX_RAIN, weather.ENDS);
assert.equal(m.WX_RAIN_AT, p.minutely_15.time[4]);

// Light snow under 0.1 mm still counts while the hourly code says snow (live Moscow case).
p = payload({code: 71, currentRain: 0.03, hourCodes: [71, 71, 71, 3, 3, 3, 3, 3, 3, 3],
  quarters: [0.03, 0.03, 0.03, 0.03, 0.03, 0.03, 0.03, 0.03, 0.03, 0.03, 0.03, 0, 0, 0].concat(Array(14).fill(0))});
m = weather.weatherMessage(p, NOW);
assert.equal(m.WX_RAIN, weather.ENDS + 4);
assert.ok(m.WX_RAIN_AT > p.minutely_15.time[1], 'light snow must not end at the first quarter-hour');

// Rain later: dry now, wet from the tenth slot.
p = payload({code: 3, currentRain: 0, quarters: Array(9).fill(0).concat(Array(19).fill(0.6))});
m = weather.weatherMessage(p, NOW);
assert.equal(m.WX_RAIN, weather.STARTS);
assert.equal(m.WX_RAIN_AT, p.minutely_15.time[9]);

// Snow later flags the snow bit through the hourly code.
p = payload({code: 3, currentRain: 0, hourCodes: Array(10).fill(73), quarters: Array(9).fill(0).concat(Array(19).fill(0.6))});
assert.equal(weather.weatherMessage(p, NOW).WX_RAIN, weather.STARTS + 4);

// Dry for six hours.
p = payload({code: 0, currentRain: 0});
m = weather.weatherMessage(p, NOW);
assert.equal(m.WX_RAIN, weather.DRY);

// Raining through the whole window.
p = payload({quarters: Array(28).fill(2)});
assert.equal(weather.weatherMessage(p, NOW).WX_RAIN, weather.ALL);

// Missing minutely data falls back to hourly precipitation.
p = payload({noMinutely: true, code: 3, currentRain: 0});
p.hourly.precipitation[3] = 1.2;
m = weather.weatherMessage(p, NOW);
assert.equal(m.WX_RAIN, weather.STARTS);
assert.equal(m.WX_RAIN_AT, p.hourly.time[3]);

// Malformed or missing payloads produce no message.
assert.equal(weather.weatherMessage(null, NOW), null);
assert.equal(weather.weatherMessage({}, NOW), null);
assert.equal(weather.weatherMessage({current: {}}, NOW), null);
p = payload(); p.current.weather_code = 1234; assert.equal(weather.weatherMessage(p, NOW), null);
p = payload(); p.current.temperature_2m = null; assert.equal(weather.weatherMessage(p, NOW), null);
p = payload(); p.hourly.temperature_2m.pop(); assert.equal(weather.weatherMessage(p, NOW), null);
p = payload(); p.hourly.time[4] += 60; assert.equal(weather.weatherMessage(p, NOW), null);
p = payload(); p.hourly.time = p.hourly.time.slice(0, 6); assert.equal(weather.weatherMessage(p, NOW), null);
p = payload({noMinutely: true}); p.hourly.precipitation = 'x'; assert.equal(weather.weatherMessage(p, NOW), null);

// Stale: current observation more than an hour from the phone clock is rejected.
p = payload(); assert.equal(weather.weatherMessage(p, NOW + 2 * 3600), null);
assert.equal(weather.weatherMessage(p, NOW - 2 * 3600), null);

// Condition mapping.
assert.equal(weather.condition(0), 0);
assert.equal(weather.condition(45), 2);
assert.equal(weather.condition(77), 4);
assert.equal(weather.condition(99), 5);
assert.equal(weather.condition(4), null);
assert.equal(weather.condition('61'), null);

const url = new URL(weather.weatherUrl(41.893491, -87.63557));
assert.equal(url.searchParams.get('latitude'), '41.89');
assert.equal(url.searchParams.get('longitude'), '-87.64');
assert.equal(url.searchParams.get('timeformat'), 'unixtime');
assert.match(url.searchParams.get('current'), /is_day/);
assert.match(url.searchParams.get('hourly'), /precipitation/);
console.log('Harbor weather parsing checks passed');
