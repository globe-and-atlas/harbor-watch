'use strict';

var Clay = require('@rebble/clay');
var weather = require('./weather');
var refreshPeriod = 30 * 60 * 1000;
var weatherEnabled = true;
var busy = false;
var lastAttempt = 0;

function select(key, label, choices, initial) {
  return {
    type: 'select', messageKey: key, label: label, defaultValue: String(initial || 0),
    serializeValueAs: 'integer',
    options: choices.map(function (name, index) { return {label: name, value: String(index)}; })
  };
}

var clay = new Clay([
  {type: 'heading', defaultValue: 'Harbor'},
  {type: 'text', defaultValue: 'The harbor shows your current weather, day or night. Weather comes from Open-Meteo using an approximate phone location and refreshes about every 30 minutes.'},
  select('UNITS', 'Temperature', ['°F', '°C']),
  select('CLOCK', 'Time format', ['12-hour', '24-hour']),
  select('DATE', 'Date', ['Off', 'YYYY-MM-DD', 'MM/DD/YYYY', 'DD/MM/YYYY']),
  {type: 'toggle', messageKey: 'STEPS', label: 'Steps', defaultValue: true},
  {type: 'toggle', messageKey: 'WEATHER', label: 'Weather', defaultValue: true},
  {type: 'submit', defaultValue: 'Save to watch'}
], null, {autoHandleEvents: false});

function setting(value, maximum) {
  if (typeof value !== 'number' && typeof value !== 'string') return 0;
  var number = Number(value);
  return Math.floor(number) === number && number >= 0 && number <= maximum ? number : 0;
}

function toggle(value) { return value === false || value === 0 || value === '0' ? 0 : 1; }

function readSettings() {
  var saved = {};
  try { saved = JSON.parse(localStorage.getItem('clay-settings')) || {}; }
  catch (error) { console.log('Harbor settings were unreadable'); }
  return {
    UNITS: setting(saved.UNITS, 1),
    CLOCK: setting(saved.CLOCK, 1),
    DATE: setting(saved.DATE, 3),
    STEPS: toggle(saved.STEPS),
    WEATHER: toggle(saved.WEATHER)
  };
}

function sendSettings() {
  var settings = readSettings();
  weatherEnabled = settings.WEATHER === 1;
  Pebble.sendAppMessage(settings);
}

function fetchWeather(position) {
  if (!weatherEnabled) { busy = false; return; }
  var request = new XMLHttpRequest();
  request.open('GET', weather.weatherUrl(position.coords.latitude, position.coords.longitude), true);
  request.timeout = 15000;
  request.onload = function () {
    busy = false;
    if (!weatherEnabled || request.status !== 200) return;
    try {
      var message = weather.weatherMessage(JSON.parse(request.responseText), Math.floor(Date.now() / 1000));
      if (message) Pebble.sendAppMessage(message);
    } catch (error) { console.log('Harbor forecast was unreadable'); }
  };
  request.onerror = request.ontimeout = function () { busy = false; };
  request.send();
}

function refresh() {
  if (!weatherEnabled || busy || !navigator.geolocation || Date.now() - lastAttempt < 60000) return;
  busy = true;
  lastAttempt = Date.now();
  navigator.geolocation.getCurrentPosition(fetchWeather, function () { busy = false; },
    {timeout: 15000, maximumAge: refreshPeriod, enableHighAccuracy: false});
}

Pebble.addEventListener('ready', function () {
  sendSettings();
  refresh();
  setInterval(refresh, refreshPeriod);
});
Pebble.addEventListener('appmessage', function (event) {
  if (event.payload && event.payload.WX_REQUEST) refresh();
});
Pebble.addEventListener('showConfiguration', function () { Pebble.openURL(clay.generateUrl()); });
Pebble.addEventListener('webviewclosed', function (event) {
  if (!event || !event.response || event.response === 'CANCELLED') return;
  try { clay.getSettings(event.response, false); }
  catch (error) { return; }
  var wasEnabled = weatherEnabled;
  sendSettings();
  if (!wasEnabled && weatherEnabled) lastAttempt = 0;
  refresh();
});
