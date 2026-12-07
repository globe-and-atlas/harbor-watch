#pragma once
// Pure Harbor logic: no pebble.h, so tests/host/test_model.c compiles it on the Mac.
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

typedef enum { HB_CLEAR, HB_CLOUD, HB_FOG, HB_RAIN, HB_SNOW, HB_STORM, HB_CONDITION_COUNT } HbCondition;
typedef enum { HB_DRY, HB_RAIN_ENDS, HB_RAIN_STARTS, HB_RAIN_ALL } HbRainKind;

#define HB_HOURS 8
#define HB_SLOTS 6
#define HB_STALE_SECONDS (2 * 60 * 60)

// One forecast slot is packed by pkjs as temp_tenths_c * 16 + is_day * 8 + condition.
typedef struct {
    int32_t at;               // phone fetch time (unix seconds); 0 = never
    int32_t now;              // packed current conditions
    int32_t hour_at;          // start of the first hourly slot (> at)
    int32_t hours[HB_HOURS];  // packed hourly slots
    int32_t rain;             // HbRainKind + 4 when the precipitation is snow
    int32_t rain_at;          // unix seconds the rain kind refers to
} HbWeather;

typedef struct {
    int temp_tenths_c;
    bool day;
    HbCondition condition;
} HbSlot;

HbSlot hb_unpack(int32_t packed);
int32_t hb_pack(int temp_tenths_c, bool day, HbCondition condition);
bool hb_weather_fresh(const HbWeather *weather, int32_t now);
// Fills HB_SLOTS slots: slot 0 is "now", the rest are following hours. False when stale.
bool hb_slots(const HbWeather *weather, int32_t now, HbSlot out[HB_SLOTS]);
int hb_display_temp(int temp_tenths_c, bool fahrenheit);
// Scene index into the 12 scene resources: condition + (night ? 6 : 0).
int hb_scene(const HbWeather *weather, int32_t now, int local_hour, bool weather_enabled);
bool hb_local_day(int local_hour);
// Writes the rain line into buf, using hour/minute of rain_at already converted to local time.
void hb_rain_text(const HbWeather *weather, int32_t now, int at_hour, int at_minute, bool clock24,
                  char *buf, size_t size);
void hb_format_steps(int32_t steps, char *buf, size_t size);
int hb_clock_hour(int hour, bool clock24);
