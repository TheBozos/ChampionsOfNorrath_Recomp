// The game sets its frustum (worldSetFrustum) at worldInit from the aspect at gp - 0x792c and every cutscene frame from
// gp - 0x7838; the aspect only places the side clip planes, the projection does not use it. Widened, the game keeps what
// lies at the sides of a 16:9 picture.
#include "con_region.h"
#include "con_widescreen.h"

#include "con_functions.h"
#ifdef CON_EUROPE
#include "con_calls.h"
#endif

#include "bozo/context.h"

#include <array>
#include <atomic>
#include <cstdlib>
#include <cstring>

namespace con::widescreen
{
    namespace
    {
        constexpr uint32_t kWorldSetFrustum = con::region::address(0x00177810u);
        constexpr uint32_t kWorldAspect = 0x3faa3d70u;
        constexpr uint32_t kWorldFov = 0x42480000u, kWorldFar = 0x42a00000u, kWorldNear = 0x3f800000u;
        constexpr uint32_t kGuestFrame = 0x80u;

        std::function<bool()> g_source;
        std::function<void(float)> g_sink;
        std::atomic<float> g_extent{1.0f};
        bool g_env = false, g_applied = false, g_known = false;
        std::array<uint32_t, 4> g_frustum{};
        bool g_frustumWide = false;

        void worldSetFrustum(uint8_t *rdram, R5900Context *ctx, Runtime *rt)
        {
            g_frustum = {ctx->fu[12], ctx->fu[13], ctx->fu[14], ctx->fu[15]};
            g_frustumWide = g_applied;
            if (g_frustumWide)
                ctx->f[13] *= kWide;
            worldSetFrustum__Fffff_0x177810(rdram, ctx, rt);
        }

        void resetWorldFrustum(uint8_t *rdram, const R5900Context *ctx, Runtime *rt)
        {
            R5900Context own = *ctx; // guest code on the thread's context would stop at the next event due
            for (size_t i = 0; i < g_frustum.size(); ++i)
                own.fu[12 + i] = g_frustum[i];
            setRegU32(&own, 29, getRegU32(ctx, 29) - kGuestFrame);
            worldSetFrustum(rdram, &own, rt);
        }
    }

    void setSource(std::function<bool()> source) { g_source = std::move(source); }
    void setAspectSink(std::function<void(float)> sink) { g_sink = std::move(sink); }
    float extent() { return g_extent.load(std::memory_order_relaxed); }

    void state(bozo::state::Archive &a)
    {
        if (a.loading() && !a.sectionLeft())
        {
            g_frustum = {kWorldFov, 0, kWorldFar, kWorldNear};
            g_frustumWide = false;
            return;
        }
        bozo::state::fields(a, g_frustum, g_frustumWide);
    }

    void frame(uint8_t *rdram, R5900Context *ctx, Runtime *rt)
    {
        const bool wide = g_source ? g_source() : g_env;
        if (!g_known || wide != g_applied)
        {
            g_known = true;
            g_applied = wide;
            g_extent.store(wide ? kWide : 1.0f, std::memory_order_relaxed);
            if (g_sink)
                g_sink(wide ? 16.0f / 9.0f : 0.0f);
        }
        if (g_frustum[0] && g_frustumWide != wide)
        {
            if (!g_frustum[1])
                g_frustum[1] = kWorldAspect;
            resetWorldFrustum(rdram, ctx, rt);
        }
    }

    void install(bozo::port::Registry &runtime)
    {
        const char *env = std::getenv("CON_WIDESCREEN");
        g_env = env && *env && *env != '0';
        runtime.registerFunction(kWorldSetFrustum, &worldSetFrustum);
    }
}
