#include <pebble.h>
#include "config.h"
#include "model.h"

// Persist keys. Never renumber: watches in the field hold these.
enum { P_UNITS = 1, P_CLOCK = 2, P_DATE = 3, P_STEPS = 4, P_WEATHER = 5, P_WX = 10 };

typedef struct {
    int16_t scene_h;     // scene bitmap height (drawn at 0,0, full width)
    int16_t time_y;      // top of the time text box
    int16_t date_y;      // top of the date text box
    int16_t icon_y;      // centre line of the forecast icons
    int16_t icon_r;      // icon half-size
    int16_t temp_y;      // top of the temperature text box
    int16_t line_y;      // top of the rain/steps line
    int16_t steps_y;     // top of a separate steps line (round), or -1 to share line_y
    int16_t divider_y;   // horizontal rule, or -1
    int16_t slots;       // forecast slots shown
    int16_t slot_w;      // width of each slot
    int16_t edge;        // side margin for the bottom line
} Layout;

#if defined(PBL_PLATFORM_EMERY)
static const Layout L = {158, -2, 58, 169, 9, 176, 204, -1, 203, 6, 33, 6};
#define TIME_FONT RESOURCE_ID_FONT_TIME_60
#define SMALL_FONT FONT_KEY_GOTHIC_18_BOLD
#elif defined(PBL_PLATFORM_GABBRO)
static const Layout L = {178, 24, 84, 189, 8, 195, 214, 232, -1, 6, 32, 0};
#define TIME_FONT RESOURCE_ID_FONT_TIME_60
#define SMALL_FONT FONT_KEY_GOTHIC_18_BOLD
#elif defined(PBL_PLATFORM_CHALK)
static const Layout L = {116, 30, 74, 124, 6, 128, 144, 159, -1, 5, 28, 0};
#define TIME_FONT RESOURCE_ID_FONT_TIME_44
#define SMALL_FONT FONT_KEY_GOTHIC_14_BOLD
#else
static const Layout L = {108, -2, 42, 116, 6, 120, 143, -1, 141, 6, 24, 2};
#define TIME_FONT RESOURCE_ID_FONT_TIME_44
#define SMALL_FONT FONT_KEY_GOTHIC_14_BOLD
#endif

static const uint32_t SCENES[HB_CONDITION_COUNT * 2] = {
    RESOURCE_ID_SCENE_DAY_CLEAR, RESOURCE_ID_SCENE_DAY_CLOUDY, RESOURCE_ID_SCENE_DAY_FOG,
    RESOURCE_ID_SCENE_DAY_RAIN, RESOURCE_ID_SCENE_DAY_SNOW, RESOURCE_ID_SCENE_DAY_STORM,
    RESOURCE_ID_SCENE_NIGHT_CLEAR, RESOURCE_ID_SCENE_NIGHT_CLOUDY, RESOURCE_ID_SCENE_NIGHT_FOG,
    RESOURCE_ID_SCENE_NIGHT_RAIN, RESOURCE_ID_SCENE_NIGHT_SNOW, RESOURCE_ID_SCENE_NIGHT_STORM,
};

static Window *window;
static Layer *face;
static GBitmap *scene;
static int scene_index = -1;
static GFont time_font;
static bool inbox_ready;

static int units;         // 0 °F, 1 °C
static int clock_mode;    // 0 12-hour, 1 24-hour
static int date_format;   // 0 off, 1 YYYY-MM-DD, 2 MM/DD/YYYY, 3 DD/MM/YYYY
static bool steps_on = true;
static bool weather_on = true;
static HbWeather wx;
static int32_t steps = -1;  // -1 = no Health

#if HB_FIXTURE
static int32_t fixture_steps = -1;
#endif

static GColor c(GColor colour, GColor mono) { return PBL_IF_COLOR_ELSE(colour, mono); }

static void read_steps(void) {
#if defined(PBL_HEALTH)
#if HB_FIXTURE
    // Fixture builds stand in for Health data on the emulator; aplite still has no steps.
    if (fixture_steps >= 0) { steps = fixture_steps; return; }
#endif
    time_t start = time_start_of_today(), end = time(NULL);
    if (health_service_metric_accessible(HealthMetricStepCount, start, end) & HealthServiceAccessibilityMaskAvailable)
        steps = (int32_t)health_service_sum_today(HealthMetricStepCount);
    else
        steps = -1;
#else
    steps = -1;
#endif
}

// ---- icons ---------------------------------------------------------------

static void cloud(GContext *ctx, GPoint p, int r, GColor colour) {
    graphics_context_set_fill_color(ctx, colour);
    graphics_fill_circle(ctx, GPoint(p.x - r * 4 / 10, p.y + r / 10), r * 4 / 10);
    graphics_fill_circle(ctx, GPoint(p.x + r / 10, p.y - r * 2 / 10), r * 55 / 100);
    graphics_fill_circle(ctx, GPoint(p.x + r * 5 / 10, p.y + r * 15 / 100), r * 35 / 100);
    graphics_fill_rect(ctx, GRect(p.x - r * 8 / 10, p.y + r / 10, r * 165 / 100, r * 4 / 10 + 1), 0, GCornerNone);
}

static void icon(GContext *ctx, GPoint p, int r, HbSlot slot) {
    graphics_context_set_stroke_width(ctx, 1);
    switch (slot.condition) {
        case HB_CLEAR:
            if (slot.day) {
                graphics_context_set_stroke_color(ctx, c(GColorYellow, GColorWhite));
                for (int i = 0; i < 8; i++) {
                    int32_t a = TRIG_MAX_ANGLE * i / 8;
                    int sx = sin_lookup(a) * r / TRIG_MAX_RATIO, sy = -cos_lookup(a) * r / TRIG_MAX_RATIO;
                    graphics_draw_line(ctx, GPoint(p.x + sx * 7 / 10, p.y + sy * 7 / 10), GPoint(p.x + sx, p.y + sy));
                }
                graphics_context_set_fill_color(ctx, c(GColorYellow, GColorWhite));
                graphics_fill_circle(ctx, p, r / 2);
            } else {
                graphics_context_set_fill_color(ctx, c(GColorPastelYellow, GColorWhite));
                graphics_fill_circle(ctx, p, r * 6 / 10);
                graphics_context_set_fill_color(ctx, GColorBlack);
                graphics_fill_circle(ctx, GPoint(p.x + r * 4 / 10, p.y - r * 3 / 10), r * 5 / 10);
            }
            break;
        case HB_CLOUD:
            cloud(ctx, p, r, GColorWhite);
            break;
        case HB_FOG:
            graphics_context_set_stroke_color(ctx, c(GColorLightGray, GColorWhite));
            graphics_context_set_stroke_width(ctx, 2);
            for (int i = -1; i <= 1; i++)
                graphics_draw_line(ctx, GPoint(p.x - r + (i == 0 ? 2 : 0), p.y + i * r * 6 / 10),
                                   GPoint(p.x + r - (i == 0 ? 0 : 2), p.y + i * r * 6 / 10));
            break;
        case HB_RAIN:
        case HB_SNOW:
        case HB_STORM: {
            GPoint top = GPoint(p.x, p.y - r * 3 / 10);
            cloud(ctx, top, r, slot.condition == HB_STORM ? c(GColorDarkGray, GColorWhite)
                                                         : c(GColorPictonBlue, GColorWhite));
            int base = top.y + r * 6 / 10 + 1;
            if (slot.condition == HB_RAIN) {
                graphics_context_set_stroke_color(ctx, c(GColorVividCerulean, GColorWhite));
                for (int i = -1; i <= 1; i++)
                    graphics_draw_line(ctx, GPoint(p.x + i * r / 2 + 1, base + 1),
                                       GPoint(p.x + i * r / 2 - 1, base + r / 2 + 1));
            } else if (slot.condition == HB_SNOW) {
                graphics_context_set_fill_color(ctx, GColorWhite);
                for (int i = -1; i <= 1; i++)
                    graphics_fill_rect(ctx, GRect(p.x + i * r / 2 - 1, base + 1 + (i & 1) * 2, 2, 2), 0, GCornerNone);
            } else {
                graphics_context_set_stroke_color(ctx, c(GColorYellow, GColorWhite));
                graphics_context_set_stroke_width(ctx, 2);
                graphics_draw_line(ctx, GPoint(p.x + 1, base), GPoint(p.x - 2, base + r / 3));
                graphics_draw_line(ctx, GPoint(p.x - 2, base + r / 3), GPoint(p.x + 2, base + r / 3));
                graphics_draw_line(ctx, GPoint(p.x + 2, base + r / 3), GPoint(p.x - 1, base + r * 2 / 3));
            }
            break;
        }
        default:
            break;
    }
}

static void footprints(GContext *ctx, GPoint p) {
    graphics_context_set_fill_color(ctx, GColorWhite);
    graphics_fill_circle(ctx, GPoint(p.x, p.y + 2), 2);
    graphics_fill_circle(ctx, GPoint(p.x, p.y + 6), 1);
    graphics_fill_circle(ctx, GPoint(p.x + 5, p.y - 1), 2);
    graphics_fill_circle(ctx, GPoint(p.x + 5, p.y + 3), 1);
}

// ---- drawing -------------------------------------------------------------

static void text(GContext *ctx, const char *s, GFont font, GRect box, GTextAlignment align, GColor colour) {
    graphics_context_set_text_color(ctx, colour);
    graphics_draw_text(ctx, s, font, box, GTextOverflowModeFill, align, NULL);
}

// White text with a solid black outline `width` pixels thick (a rounded ring of offset
// draws), so the time reads on white snow, grey cloud and bright sky alike with no halo.
static void outlined(GContext *ctx, const char *s, GFont font, GRect box, int width) {
    for (int dx = -width; dx <= width; dx++)
        for (int dy = -width; dy <= width; dy++) {
            if ((!dx && !dy) || (width > 1 && abs(dx) == width && abs(dy) == width)) continue;
            text(ctx, s, font, GRect(box.origin.x + dx, box.origin.y + dy, box.size.w, box.size.h),
                 GTextAlignmentCenter, GColorBlack);
        }
    text(ctx, s, font, box, GTextAlignmentCenter, GColorWhite);
}

static void ensure_scene(int index) {
    if (index == scene_index && scene) return;
    if (scene) gbitmap_destroy(scene);
    scene = gbitmap_create_with_resource(SCENES[index]);
    scene_index = index;
}

static void draw_bottom(GContext *ctx, GRect bounds, GFont small, const char *left, bool show_steps) {
    char step_text[16];
    if (show_steps) hb_format_steps(steps, step_text, sizeof step_text);
    int w = bounds.size.w;
    GSize step_size = show_steps ? graphics_text_layout_get_content_size(step_text, small,
                                   GRect(0, 0, w, 30), GTextOverflowModeFill, GTextAlignmentLeft) : GSizeZero;
    int step_w = show_steps ? step_size.w + 13 : 0;
    int text_h = 30;
    if (L.steps_y >= 0 || !left || !left[0] || !show_steps) {
        // Round screens and single items: centre each item on its own line.
        if (left && left[0]) text(ctx, left, small, GRect(0, L.line_y, w, text_h), GTextAlignmentCenter, GColorWhite);
        if (show_steps) {
            int y = (left && left[0] && L.steps_y >= 0) ? L.steps_y : L.line_y;
            int x = (w - step_w) / 2;
            footprints(ctx, GPoint(x + 1, y + (small == fonts_get_system_font(FONT_KEY_GOTHIC_14_BOLD) ? 7 : 9)));
            text(ctx, step_text, small, GRect(x + 13, y, step_size.w + 2, text_h), GTextAlignmentLeft, GColorWhite);
        }
        return;
    }
    int x = w - L.edge - step_w;
    int room = x - 4 - L.edge;
    GFont left_font = small;
    if (graphics_text_layout_get_content_size(left, small, GRect(0, 0, w, text_h), GTextOverflowModeFill,
                                              GTextAlignmentLeft).w > room)
        left_font = fonts_get_system_font(FONT_KEY_GOTHIC_14);  // 144-wide screens: fit "RAIN ENDS 11:30"
    text(ctx, left, left_font, GRect(L.edge, L.line_y, room + 2, text_h), GTextAlignmentLeft, GColorWhite);
    int mid = L.line_y + (small == fonts_get_system_font(FONT_KEY_GOTHIC_14_BOLD) ? 7 : 9);
    graphics_context_set_stroke_color(ctx, c(GColorDarkGray, GColorWhite));
    graphics_draw_line(ctx, GPoint(x - 3, mid - 5), GPoint(x - 3, mid + 7));
    footprints(ctx, GPoint(x + 1, mid));
    text(ctx, step_text, small, GRect(x + 13, L.line_y, step_size.w + 2, text_h), GTextAlignmentLeft, GColorWhite);
}

static void draw(Layer *layer, GContext *ctx) {
    GRect bounds = layer_get_bounds(layer);
    int w = bounds.size.w;
    time_t now = time(NULL);
    struct tm *local = localtime(&now);
    struct tm t = *local;

    ensure_scene(hb_scene(&wx, (int32_t)now, t.tm_hour, weather_on));
    graphics_context_set_fill_color(ctx, GColorBlack);
    graphics_fill_rect(ctx, bounds, 0, GCornerNone);
    if (scene) {
        graphics_context_set_compositing_mode(ctx, GCompOpSet);
        graphics_draw_bitmap_in_rect(ctx, scene, GRect(0, 0, w, L.scene_h));
    }

    GFont small = fonts_get_system_font(SMALL_FONT);
    char clock_text[8];
    snprintf(clock_text, sizeof clock_text, clock_mode ? "%02d:%02d" : "%d:%02d",
             hb_clock_hour(t.tm_hour, clock_mode == 1), t.tm_min);
    outlined(ctx, clock_text, time_font, GRect(0, L.time_y, w, 70), 2);
    if (date_format > 0) {
        static const char *const formats[] = {"", "%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y"};
        char date_text[16];
        strftime(date_text, sizeof date_text, formats[date_format], &t);
        outlined(ctx, date_text, small, GRect(0, L.date_y, w, 24), 1);
    }

    if (L.divider_y >= 0) {
        graphics_context_set_stroke_color(ctx, c(GColorDarkGray, GColorWhite));
        graphics_draw_line(ctx, GPoint(L.edge, L.divider_y), GPoint(w - 1 - L.edge, L.divider_y));
    }

    HbSlot slots[HB_SLOTS];
    bool fresh = weather_on && hb_slots(&wx, (int32_t)now, slots);
    bool show_steps = steps_on && steps >= 0;
    GRect row = GRect(0, L.icon_y - L.icon_r - 4, w, L.temp_y + 22 - (L.icon_y - L.icon_r - 4));
    GFont big = fonts_get_system_font(PBL_IF_RECT_ELSE(FONT_KEY_GOTHIC_24_BOLD, FONT_KEY_GOTHIC_18_BOLD));
    if (fresh) {
        int left = (w - L.slots * L.slot_w) / 2;
        for (int i = 0; i < L.slots; i++) {
            int cx = left + i * L.slot_w + L.slot_w / 2;
            icon(ctx, GPoint(cx, L.icon_y), L.icon_r, slots[i]);
            char temp[8];
            snprintf(temp, sizeof temp, "%d°", hb_display_temp(slots[i].temp_tenths_c, units == 0));
            text(ctx, temp, small, GRect(cx - L.slot_w / 2 - 4, L.temp_y, L.slot_w + 8, 24), GTextAlignmentCenter, GColorWhite);
        }
        char rain[24];
        time_t at = wx.rain_at;
        struct tm at_tm = *localtime(&at);
        hb_rain_text(&wx, (int32_t)now, at_tm.tm_hour, at_tm.tm_min, clock_mode == 1, rain, sizeof rain);
        draw_bottom(ctx, bounds, small, rain, show_steps);
    } else {
        char label[16];
        if (weather_on) {
            snprintf(label, sizeof label, "NO WEATHER");
        } else {
            strftime(label, sizeof label, "%A", &t);
            for (char *p = label; *p; p++) if (*p >= 'a' && *p <= 'z') *p -= 32;
        }
        GRect box = GRect(0, row.origin.y + (row.size.h - 30) / 2, w, 30);
        text(ctx, label, big, box, GTextAlignmentCenter, weather_on ? c(GColorLightGray, GColorWhite) : GColorWhite);
        draw_bottom(ctx, bounds, small, "", show_steps);
    }
}

// ---- messages ------------------------------------------------------------

static bool read_int(DictionaryIterator *it, uint32_t key, int32_t *value) {
    Tuple *tuple = dict_find(it, key);
    if (!tuple || (tuple->type != TUPLE_INT && tuple->type != TUPLE_UINT)) return false;
    switch (tuple->length) {
        case 1: *value = tuple->type == TUPLE_INT ? (int32_t)tuple->value->int8 : tuple->value->uint8; break;
        case 2: *value = tuple->type == TUPLE_INT ? (int32_t)tuple->value->int16 : tuple->value->uint16; break;
        case 4: *value = tuple->value->int32; break;
        default: return false;
    }
    return true;
}

static void setting(DictionaryIterator *it, uint32_t key, uint32_t persist_key, int maximum, int *target) {
    int32_t value;
    if (read_int(it, key, &value) && value >= 0 && value <= maximum && value != *target) {
        *target = value;
        persist_write_int(persist_key, value);
    }
}

static void request_weather(void) {
    if (!weather_on || !inbox_ready || !connection_service_peek_pebble_app_connection()) return;
    DictionaryIterator *out;
    if (app_message_outbox_begin(&out) == APP_MSG_OK) {
        dict_write_uint8(out, MESSAGE_KEY_WX_REQUEST, 1);
        app_message_outbox_send();
    }
}

static void inbox(DictionaryIterator *it, void *context) {
    (void)context;
    int32_t value;
#if HB_FIXTURE
    if (read_int(it, 20001, &value)) { fixture_steps = value; read_steps(); }
#endif
    setting(it, MESSAGE_KEY_UNITS, P_UNITS, 1, &units);
    setting(it, MESSAGE_KEY_CLOCK, P_CLOCK, 1, &clock_mode);
    setting(it, MESSAGE_KEY_DATE, P_DATE, 3, &date_format);
    if (read_int(it, MESSAGE_KEY_STEPS, &value) && (value == 0 || value == 1)) {
        steps_on = value;
        persist_write_bool(P_STEPS, steps_on);
    }
    if (read_int(it, MESSAGE_KEY_WEATHER, &value) && (value == 0 || value == 1) && (bool)value != weather_on) {
        weather_on = value;
        persist_write_bool(P_WEATHER, weather_on);
        if (!weather_on) {
            wx = (HbWeather){0};
            persist_delete(P_WX);
        }
    }
    HbWeather next;
    bool ok = weather_on && read_int(it, MESSAGE_KEY_WX_AT, &next.at) &&
              read_int(it, MESSAGE_KEY_WX_NOW, &next.now) &&
              read_int(it, MESSAGE_KEY_WX_HOUR_AT, &next.hour_at) &&
              read_int(it, MESSAGE_KEY_WX_RAIN, &next.rain) &&
              read_int(it, MESSAGE_KEY_WX_RAIN_AT, &next.rain_at);
    for (int i = 0; ok && i < HB_HOURS; i++) ok = read_int(it, MESSAGE_KEY_WX_H0 + i, &next.hours[i]);
    if (ok && hb_weather_fresh(&next, (int32_t)time(NULL)) && next.rain >= 0 && next.rain <= 7 &&
        (next.at >= wx.at || !hb_weather_fresh(&wx, (int32_t)time(NULL)))) {
        wx = next;
        persist_write_data(P_WX, &wx, sizeof wx);
    }
    layer_mark_dirty(face);
}

static void tick(struct tm *clock, TimeUnits units_changed) {
    (void)units_changed;
    read_steps();
    // Refresh weather every 30 minutes; the phone also refreshes on its own timer.
    if (clock->tm_min % 30 == 0) request_weather();
    layer_mark_dirty(face);
}

#if defined(PBL_HEALTH)
static void health(HealthEventType event, void *context) {
    (void)context;
    if (event == HealthEventMovementUpdate || event == HealthEventSignificantUpdate) {
        read_steps();
        layer_mark_dirty(face);
    }
}
#endif

static void connected(bool is_connected) {
    if (is_connected) request_weather();
}

static void init(void) {
    if (persist_exists(P_UNITS)) units = persist_read_int(P_UNITS);
    if (persist_exists(P_CLOCK)) clock_mode = persist_read_int(P_CLOCK);
    if (persist_exists(P_DATE)) date_format = persist_read_int(P_DATE);
    if (persist_exists(P_STEPS)) steps_on = persist_read_bool(P_STEPS);
    if (persist_exists(P_WEATHER)) weather_on = persist_read_bool(P_WEATHER);
    if (units < 0 || units > 1) units = 0;
    if (clock_mode < 0 || clock_mode > 1) clock_mode = 0;
    if (date_format < 0 || date_format > 3) date_format = 0;
    if (weather_on && persist_get_size(P_WX) == (int)sizeof wx) persist_read_data(P_WX, &wx, sizeof wx);

    time_font = fonts_load_custom_font(resource_get_handle(TIME_FONT));
    read_steps();
    window = window_create();
    Layer *root = window_get_root_layer(window);
    face = layer_create(layer_get_bounds(root));
    layer_set_update_proc(face, draw);
    layer_add_child(root, face);
    window_stack_push(window, false);
    tick_timer_service_subscribe(MINUTE_UNIT, tick);
#if defined(PBL_HEALTH)
    health_service_events_subscribe(health, NULL);
#endif
    app_message_register_inbox_received(inbox);
    inbox_ready = app_message_open(384, 64) == APP_MSG_OK;
    connection_service_subscribe((ConnectionHandlers){.pebble_app_connection_handler = connected});
}

static void deinit(void) {
    connection_service_unsubscribe();
    tick_timer_service_unsubscribe();
#if defined(PBL_HEALTH)
    health_service_events_unsubscribe();
#endif
    app_message_deregister_callbacks();
    if (scene) gbitmap_destroy(scene);
    fonts_unload_custom_font(time_font);
    layer_destroy(face);
    window_destroy(window);
}

int main(void) {
    init();
    app_event_loop();
    deinit();
}
