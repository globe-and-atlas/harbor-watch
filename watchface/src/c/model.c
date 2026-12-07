#include "model.h"
#include <stdio.h>

HbSlot hb_unpack(int32_t packed) {
    int32_t low = ((packed % 16) + 16) % 16;
    int condition = low & 7;
    HbSlot slot = {
        .temp_tenths_c = (int)((packed - low) / 16),
        .day = (low & 8) != 0,
        .condition = condition < HB_CONDITION_COUNT ? (HbCondition)condition : HB_CLOUD,
    };
    return slot;
}

int32_t hb_pack(int temp_tenths_c, bool day, HbCondition condition) {
    return (int32_t)temp_tenths_c * 16 + (day ? 8 : 0) + (int32_t)condition;
}

bool hb_weather_fresh(const HbWeather *weather, int32_t now) {
    if (!weather || weather->at <= 0) return false;
    if (now - weather->at >= HB_STALE_SECONDS) return false;
    if (weather->at - now > 10 * 60) return false;  // phone clock far ahead of the watch
    return weather->hour_at > weather->at && weather->hour_at - weather->at <= 3600;
}

bool hb_slots(const HbWeather *weather, int32_t now, HbSlot out[HB_SLOTS]) {
    if (!hb_weather_fresh(weather, now)) return false;
    int first;
    if (now < weather->hour_at) {
        out[0] = hb_unpack(weather->now);
        first = 0;
        for (int i = 1; i < HB_SLOTS; i++) out[i] = hb_unpack(weather->hours[first + i - 1]);
        return true;
    }
    first = (int)((now - weather->hour_at) / 3600);
    if (first + HB_SLOTS > HB_HOURS) return false;
    for (int i = 0; i < HB_SLOTS; i++) out[i] = hb_unpack(weather->hours[first + i]);
    return true;
}

int hb_display_temp(int temp_tenths_c, bool fahrenheit) {
    int tenths = fahrenheit ? temp_tenths_c * 9 / 5 + 320 : temp_tenths_c;
    return tenths >= 0 ? (tenths + 5) / 10 : -((-tenths + 5) / 10);
}

bool hb_local_day(int local_hour) { return local_hour >= 7 && local_hour < 19; }

int hb_scene(const HbWeather *weather, int32_t now, int local_hour, bool weather_enabled) {
    HbSlot slots[HB_SLOTS];
    if (weather_enabled && hb_slots(weather, now, slots))
        return (int)slots[0].condition + (slots[0].day ? 0 : HB_CONDITION_COUNT);
    return HB_CLEAR + (hb_local_day(local_hour) ? 0 : HB_CONDITION_COUNT);
}

int hb_clock_hour(int hour, bool clock24) {
    if (clock24) return hour;
    hour %= 12;
    return hour == 0 ? 12 : hour;
}

void hb_rain_text(const HbWeather *weather, int32_t now, int at_hour, int at_minute, bool clock24,
                  char *buf, size_t size) {
    int kind = weather->rain & 3;
    const char *word = (weather->rain & 4) ? "SNOW" : "RAIN";
    bool passed = now >= weather->rain_at;
    int hour = hb_clock_hour(at_hour, clock24);
    switch (kind) {
        case HB_RAIN_ENDS:
            if (passed) snprintf(buf, size, "%s ENDED", word);
            else snprintf(buf, size, clock24 ? "%s ENDS %02d:%02d" : "%s ENDS %d:%02d", word, hour, at_minute);
            break;
        case HB_RAIN_STARTS:
            if (passed) snprintf(buf, size, "%s NOW", word);
            else snprintf(buf, size, clock24 ? "%s AT %02d:%02d" : "%s AT %d:%02d", word, hour, at_minute);
            break;
        case HB_RAIN_ALL:
            snprintf(buf, size, "%s 6H+", word);
            break;
        default:
            snprintf(buf, size, "DRY 6H");
    }
}

void hb_format_steps(int32_t steps, char *buf, size_t size) {
    if (steps < 0) steps = 0;
    if (steps >= 1000000) snprintf(buf, size, "%ld,%03ld,%03ld", (long)(steps / 1000000),
                                   (long)(steps / 1000 % 1000), (long)(steps % 1000));
    else if (steps >= 1000) snprintf(buf, size, "%ld,%03ld", (long)(steps / 1000), (long)(steps % 1000));
    else snprintf(buf, size, "%ld", (long)steps);
}
