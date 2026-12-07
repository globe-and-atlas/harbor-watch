'use strict';
// Open-Meteo parsing for Harbor. Pure functions; tests/host/test_weather.js covers them.

var CLEAR = 0, CLOUD = 1, FOG = 2, RAIN = 3, SNOW = 4, STORM = 5;
var HOURS = 8;              // watch shows 6 slots and may slide up to 2 hours while data is fresh
var WINDOW = 6 * 3600;      // rain line looks 6 hours ahead
var WET_MM = 0.1;           // precipitation at or above this counts as wet
var DRY = 0, ENDS = 1, STARTS = 2, ALL = 3;

function condition(code) {
  if (typeof code !== 'number' || Math.floor(code) !== code) return null;
  if (code === 0) return CLEAR;
  if (code >= 1 && code <= 3) return CLOUD;
  if (code === 45 || code === 48) return FOG;
  if ([51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82].indexOf(code) !== -1) return RAIN;
  if ([71, 73, 75, 77, 85, 86].indexOf(code) !== -1) return SNOW;
  if ([95, 96, 99].indexOf(code) !== -1) return STORM;
  return null;
}

function isNumber(value) { return typeof value === 'number' && isFinite(value); }
function isInt(value) { return isNumber(value) && Math.floor(value) === value; }

// Same packing as hb_pack() in model.c: tenths of a degree C * 16 + is_day * 8 + condition.
function pack(celsius, isDay, kind) {
  return Math.round(celsius * 10) * 16 + (isDay ? 8 : 0) + kind;
}

function wetSeries(payload) {
  // Prefer 15-minute precipitation; fall back to hourly.
  var sources = [payload.minutely_15, payload.hourly];
  for (var s = 0; s < sources.length; s++) {
    var block = sources[s];
    if (!block || !Array.isArray(block.time) || !Array.isArray(block.precipitation) ||
        block.time.length !== block.precipitation.length || block.time.length < 2) continue;
    var ok = true;
    for (var i = 0; i < block.time.length; i++) {
      if (!isInt(block.time[i]) || !isNumber(block.precipitation[i])) { ok = false; break; }
    }
    if (ok) {
      var step = block.time[1] - block.time[0];
      return block.time.map(function (t, index) {
        var mm = block.precipitation[index];
        // Light snow or drizzle under the threshold still counts while the hourly code says
        // it is precipitating (live Moscow snow at 0.03 mm/15 min read as "SNOW ENDS" in 8 min).
        var kind = hourlyKindAt(payload.hourly, t);
        var falling = kind === RAIN || kind === SNOW || kind === STORM;
        return {at: t, step: step, wet: mm >= WET_MM || (mm > 0 && falling)};
      });
    }
  }
  return null;
}

function hourlyKindAt(hourly, at) {
  var best = null;
  for (var i = 0; i < hourly.time.length; i++) if (hourly.time[i] <= at) best = condition(hourly.weather_code[i]);
  return best;
}

// Returns {kind, at, snow} for the rain line, or null when the data can't support one.
function rainLine(payload, now, currentKind) {
  var series = wetSeries(payload);
  if (!series) return null;
  var current = payload.current;
  var wetNow = (isNumber(current.precipitation) && current.precipitation >= WET_MM) ||
    currentKind === RAIN || currentKind === SNOW || currentKind === STORM;
  var ahead = series.filter(function (slot) { return slot.at > now && slot.at <= now + WINDOW; });
  if (!ahead.length) return null;
  var i;
  if (wetNow) {
    // Rain "ends" only when it stays dry for at least 30 minutes: live Vancouver data paused for
    // one quarter-hour and resumed, which would have shown a misleading end time.
    for (i = 0; i < ahead.length; i++) {
      if (ahead[i].wet) continue;
      var dryUntil = i;
      while (dryUntil + 1 < ahead.length && !ahead[dryUntil + 1].wet) dryUntil++;
      var dryFor = ahead[dryUntil].at + ahead[dryUntil].step - ahead[i].at;
      if (dryFor >= 1800 || dryUntil === ahead.length - 1) return {kind: ENDS, at: ahead[i].at, snow: currentKind === SNOW};
      i = dryUntil;
    }
    return {kind: ALL, at: now, snow: currentKind === SNOW};
  }
  for (i = 0; i < ahead.length; i++) {
    if (ahead[i].wet) return {kind: STARTS, at: ahead[i].at, snow: hourlyKindAt(payload.hourly, ahead[i].at) === SNOW};
  }
  return {kind: DRY, at: now + WINDOW, snow: false};
}

// Builds the AppMessage for the watch, or null for a malformed / stale payload.
function weatherMessage(payload, now) {
  var current = payload && payload.current;
  var hourly = payload && payload.hourly;
  if (!current || !hourly) return null;
  if (!isInt(current.time) || Math.abs(now - current.time) > 3600) return null;
  if (!isNumber(current.temperature_2m) || !isNumber(current.is_day)) return null;
  var currentKind = condition(current.weather_code);
  if (currentKind === null) return null;
  var keys = ['time', 'temperature_2m', 'weather_code', 'is_day'];
  for (var k = 0; k < keys.length; k++) {
    if (!Array.isArray(hourly[keys[k]]) || hourly[keys[k]].length !== hourly.time.length) return null;
  }
  var first = -1;
  for (var f = 0; f < hourly.time.length; f++) {
    if (isInt(hourly.time[f]) && hourly.time[f] > now) { first = f; break; }
  }
  if (first < 0 || first + HOURS > hourly.time.length) return null;
  var hourAt = hourly.time[first];
  if (hourAt - now > 3600) return null;
  var message = {
    WX_AT: now,
    WX_NOW: pack(current.temperature_2m, current.is_day === 1, currentKind),
    WX_HOUR_AT: hourAt
  };
  for (var h = 0; h < HOURS; h++) {
    var index = first + h;
    var kind = condition(hourly.weather_code[index]);
    if (hourly.time[index] !== hourAt + h * 3600 || kind === null ||
        !isNumber(hourly.temperature_2m[index]) || !isNumber(hourly.is_day[index])) return null;
    message['WX_H' + h] = pack(hourly.temperature_2m[index], hourly.is_day[index] === 1, kind);
  }
  var rain = rainLine(payload, now, currentKind);
  if (!rain) return null;
  message.WX_RAIN = rain.kind + (rain.snow ? 4 : 0);
  message.WX_RAIN_AT = rain.at;
  return message;
}

function weatherUrl(latitude, longitude) {
  return 'https://api.open-meteo.com/v1/forecast?latitude=' + latitude.toFixed(2) +
    '&longitude=' + longitude.toFixed(2) +
    '&current=temperature_2m,weather_code,is_day,precipitation' +
    '&hourly=temperature_2m,weather_code,is_day,precipitation' +
    '&minutely_15=precipitation&forecast_hours=10&forecast_minutely_15=28&timeformat=unixtime';
}

module.exports = {
  condition: condition, pack: pack, rainLine: rainLine, weatherMessage: weatherMessage,
  weatherUrl: weatherUrl, DRY: DRY, ENDS: ENDS, STARTS: STARTS, ALL: ALL
};
