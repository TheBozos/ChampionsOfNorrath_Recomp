// Widescreen: the game's frustum widened to 16:9 and every native layer drawn on a screen 4/3 wider, the HUD kept 4:3.
#pragma once

#include "bozo/port.h"

#include <functional>

namespace con::widescreen
{
    constexpr float kWide = 4.0f / 3.0f;

    // The setting, read once a frame on the game thread (CON_WIDESCREEN=1 without one).
    void setSource(std::function<bool()> source);
    // Called with the picture's aspect whenever it changes.
    void setAspectSink(std::function<void(float aspect)> sink);

    // 1, or kWide while the picture is 16:9: the screen's width over the 4:3 one's.
    float extent();

    void frame(uint8_t *rdram, R5900Context *ctx, Runtime *rt);
    void install(bozo::port::Registry &runtime);
}
