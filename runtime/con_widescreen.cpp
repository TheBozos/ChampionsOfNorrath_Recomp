// The game sets its frustum (worldSetFrustum) at worldInit from the aspect at gp - 0x792c and every cutscene frame from
// gp - 0x7838; the aspect only places the side clip planes, the projection does not use it. Widened, the game keeps what
// lies at the sides of a 16:9 picture.
#include "con_widescreen.h"

#include "con_functions.h"

#include "bozo/context.h"

#include <atomic>
#include <cstdlib>
#include <cstring>

namespace con::widescreen
{
    namespace
    {
        constexpr uint32_t kWorldSetFrustum = 0x00177810u;
        constexpr uint32_t kWorldAspect = 0x792cu;
        constexpr uint32_t kWorldFov = 0x42480000u, kWorldFar = 0x42a00000u, kWorldNear = 0x3f800000u;
        constexpr uint32_t kGuestFrame = 0x80u;

        std::function<bool()> g_source;
        std::function<void(float)> g_sink;
        std::atomic<float> g_extent{1.0f};
        bool g_env = false, g_applied = false, g_known = false;

        void worldSetFrustum(uint8_t *rdram, R5900Context *ctx, Runtime *rt)
        {
            ctx->f[13] *= g_extent.load(std::memory_order_relaxed);
            worldSetFrustum__Fffff_0x177810(rdram, ctx, rt);
        }

        void resetWorldFrustum(uint8_t *rdram, R5900Context *ctx, Runtime *rt)
        {
            const R5900Context saved = *ctx;
            uint32_t aspect;
            std::memcpy(&aspect, rdram + ((getRegU32(ctx, 28) - kWorldAspect) & 0x1ffffffu), 4);
            ctx->fu[12] = kWorldFov;
            ctx->fu[13] = aspect;
            ctx->fu[14] = kWorldFar;
            ctx->fu[15] = kWorldNear;
            setRegU32(ctx, 29, getRegU32(ctx, 29) - kGuestFrame);
            worldSetFrustum(rdram, ctx, rt);
            *ctx = saved;
        }
    }

    void setSource(std::function<bool()> source) { g_source = std::move(source); }
    void setAspectSink(std::function<void(float)> sink) { g_sink = std::move(sink); }
    float extent() { return g_extent.load(std::memory_order_relaxed); }

    void frame(uint8_t *rdram, R5900Context *ctx, Runtime *rt)
    {
        const bool wide = g_source ? g_source() : g_env;
        if (g_known && wide == g_applied)
            return;
        const bool changed = g_known;
        g_known = true;
        g_applied = wide;
        g_extent.store(wide ? kWide : 1.0f, std::memory_order_relaxed);
        if (g_sink)
            g_sink(wide ? 16.0f / 9.0f : 0.0f);
        if (changed)
            resetWorldFrustum(rdram, ctx, rt);
    }

    void install(bozo::port::Registry &runtime)
    {
        const char *env = std::getenv("CON_WIDESCREEN");
        g_env = env && *env && *env != '0';
        runtime.registerFunction(kWorldSetFrustum, &worldSetFrustum);
    }
}
