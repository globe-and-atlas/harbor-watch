// Host tests for Harbor's pure logic: cc -I watchface/src/c tests/host/test_model.c watchface/src/c/model.c
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "model.h"

static HbWeather sample(int32_t at) {
    HbWeather w = {0};
    w.at = at;
    w.hour_at = (at / 3600 + 1) * 3600;
    w.now = hb_pack(122, true, HB_RAIN);
    for (int i = 0; i < HB_HOURS; i++) w.hours[i] = hb_pack(130 + i * 10, i < 5, i < 2 ? HB_RAIN : HB_CLEAR);
    w.rain = HB_RAIN_ENDS;
    w.rain_at = w.hour_at + 1800;
    return w;
}

int main(void) {
    // Packing round-trips, including negative temperatures.
    HbSlot s = hb_unpack(hb_pack(-45, false, HB_SNOW));
    assert(s.temp_tenths_c == -45 && !s.day && s.condition == HB_SNOW);
    s = hb_unpack(hb_pack(305, true, HB_STORM));
    assert(s.temp_tenths_c == 305 && s.day && s.condition == HB_STORM);
    assert(hb_unpack(7).condition == HB_CLOUD);  // out-of-range condition degrades safely

    // Units.
    assert(hb_display_temp(122, false) == 12);
    assert(hb_display_temp(122, true) == 54);
    assert(hb_display_temp(-45, false) == -5);
    assert(hb_display_temp(-200, true) == -4);

    // Freshness: fresh under 2 hours, stale at 2 hours, never-fetched is stale.
    int32_t t0 = 1764930120;
    HbWeather w = sample(t0);
    assert(hb_weather_fresh(&w, t0));
    assert(hb_weather_fresh(&w, t0 + HB_STALE_SECONDS - 1));
    assert(!hb_weather_fresh(&w, t0 + HB_STALE_SECONDS));
    assert(!hb_weather_fresh(&w, t0 - 3600));  // phone clock an hour ahead of the watch
    HbWeather empty = {0};
    assert(!hb_weather_fresh(&empty, t0));
    assert(!hb_weather_fresh(NULL, t0));

    // Slots: slot 0 is the current observation before the first hour, then the hourly block.
    HbSlot slots[HB_SLOTS];
    assert(hb_slots(&w, t0, slots));
    assert(slots[0].temp_tenths_c == 122 && slots[1].temp_tenths_c == 130 && slots[5].temp_tenths_c == 170);
    assert(hb_slots(&w, w.hour_at + 3600 + 5, slots));
    assert(slots[0].temp_tenths_c == 140 && slots[5].temp_tenths_c == 190);
    assert(!hb_slots(&w, t0 + HB_STALE_SECONDS, slots));

    // Scene mapping: condition + 6 at night; fallback by local hour when stale or off.
    assert(hb_scene(&w, t0, 3, true) == HB_RAIN);
    assert(hb_scene(&w, w.hour_at + 5 * 3600 - HB_STALE_SECONDS + 10, 12, true) >= 0);
    HbWeather night = w;
    night.now = hb_pack(50, false, HB_SNOW);
    assert(hb_scene(&night, t0, 12, true) == HB_SNOW + HB_CONDITION_COUNT);
    assert(hb_scene(&w, t0, 12, false) == HB_CLEAR);
    assert(hb_scene(&w, t0, 22, false) == HB_CLEAR + HB_CONDITION_COUNT);
    assert(hb_scene(&w, t0 + HB_STALE_SECONDS, 6, true) == HB_CLEAR + HB_CONDITION_COUNT);
    assert(hb_scene(&empty, t0, 7, true) == HB_CLEAR);

    // Rain line.
    char buf[32];
    hb_rain_text(&w, t0, 11, 30, false, buf, sizeof buf);
    assert(strcmp(buf, "RAIN ENDS 11:30") == 0);
    hb_rain_text(&w, t0, 23, 30, false, buf, sizeof buf);
    assert(strcmp(buf, "RAIN ENDS 11:30") == 0);
    hb_rain_text(&w, t0, 9, 5, true, buf, sizeof buf);
    assert(strcmp(buf, "RAIN ENDS 09:05") == 0);
    hb_rain_text(&w, w.rain_at, 11, 30, false, buf, sizeof buf);
    assert(strcmp(buf, "RAIN ENDED") == 0);
    w.rain = HB_RAIN_STARTS + 4;
    hb_rain_text(&w, t0, 14, 15, true, buf, sizeof buf);
    assert(strcmp(buf, "SNOW AT 14:15") == 0);
    hb_rain_text(&w, w.rain_at + 1, 14, 15, true, buf, sizeof buf);
    assert(strcmp(buf, "SNOW NOW") == 0);
    w.rain = HB_DRY;
    hb_rain_text(&w, t0, 0, 0, false, buf, sizeof buf);
    assert(strcmp(buf, "DRY 6H") == 0);
    w.rain = HB_RAIN_ALL;
    hb_rain_text(&w, t0, 0, 0, false, buf, sizeof buf);
    assert(strcmp(buf, "RAIN 6H+") == 0);

    // Clock hours and steps.
    assert(hb_clock_hour(0, false) == 12 && hb_clock_hour(13, false) == 1 && hb_clock_hour(13, true) == 13);
    hb_format_steps(6214, buf, sizeof buf); assert(strcmp(buf, "6,214") == 0);
    hb_format_steps(999, buf, sizeof buf); assert(strcmp(buf, "999") == 0);
    hb_format_steps(1000005, buf, sizeof buf); assert(strcmp(buf, "1,000,005") == 0);
    hb_format_steps(-3, buf, sizeof buf); assert(strcmp(buf, "0") == 0);
    puts("Harbor model checks passed");
    return 0;
}
