// The game's 2D drawn natively: what _textureDrawColor builds as GS packets goes to the renderer's overlay.
#include "con_region.h"
#include "con_overlay.h"

#include "con_textures.h"
#include "con_widescreen.h"

#include "bozo/context.h"
#include "bozo/render/renderer.h"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <memory>
#include <unordered_map>
#include <vector>

namespace con::overlay
{
    namespace
    {
        constexpr uint32_t kTextureDrawColor = con::region::address(0x0016e658u), kTextureDrawColorSpecialHalo = con::region::address(0x0016e050u);
        constexpr uint32_t kFontPrint = con::region::address(0x00173958u), kFontScissor = con::region::address(0x00172e88u);
        constexpr uint32_t kTextureDrawSuperColor = con::region::address(0x0016e860u), kTextureDrawFloat = con::region::address(0x0016d978u);
        constexpr uint32_t kRectangleDraw = con::region::address(0x0016ec08u);
        constexpr uint32_t kFontEnd = con::region::address(0x00172f88u);
        constexpr int32_t kFontsSkipped = con::region::offset(-0x1324);
        constexpr int32_t kScreenRed = con::region::offset(-0x35c4), kScreenGreen = con::region::offset(-0x35c0), kScreenBlue = con::region::offset(-0x35bc);
        constexpr int32_t kFontLayer = con::region::offset(-0x1048), kScissorScroll = con::region::offset(-0x35e0), kDisplayBlank = con::region::offset(-0x35e4);
        constexpr int32_t kCurrentFont = con::region::offset(-0x1064), kFontColour = con::region::offset(-0x1068), kFontAlpha = con::region::offset(-0x38d8);
        constexpr int32_t kNoGlyph = 0x7ff;
        constexpr uint16_t kStoredAsFields = 0x0040;
        constexpr int32_t kFieldMode = con::region::offset(-0x3544), kFullHeightMode = con::region::offset(-0x357c);
        constexpr float kOriginX = 2048.0f - (region::width / 2.0f), kOriginY = 2048.0f - (region::height / 2.0f);
        constexpr size_t kMaxCached = 4096;

        std::unordered_map<uint64_t, std::shared_ptr<const bozo::render::Texture>> g_textures;

        uint32_t gpWord(const uint8_t *rdram, const R5900Context *ctx, int32_t offset)
        {
            uint32_t value;
            std::memcpy(&value, rdram + ((getRegU32(ctx, 28) + uint32_t(offset)) & 0x1ffffffu), 4);
            return value;
        }

        template <typename T>
        T guest(const uint8_t *rdram, uint32_t address)
        {
            T value;
            std::memcpy(&value, rdram + (address & 0x1ffffffu), sizeof(T));
            return value;
        }

        void interleaveFields(bozo::render::Texture &texture)
        {
            const std::vector<uint32_t> stacked = texture.rgba;
            const uint32_t field = texture.height / 2;
            for (uint32_t y = 0; y < field * 2; ++y)
                std::memcpy(&texture.rgba[size_t(y) * texture.width],
                            &stacked[size_t(y / 2 + (y & 1) * field) * texture.width], texture.width * 4u);
        }

        std::shared_ptr<const bozo::render::Texture> cachedTexture(const uint8_t *rdram, uint32_t address, bool interleave)
        {
            const uint64_t key = con::textures::lumpKey(rdram, address) ^ uint64_t(interleave);
            if (const auto found = g_textures.find(key); found != g_textures.end())
                return found->second;
            auto texture = std::make_shared<bozo::render::Texture>();
            if (!con::textures::decodeLump(rdram, address, *texture))
                return nullptr;
            if (interleave)
                interleaveFields(*texture);
            texture->key = key;
            texture->version = 1;
            if (g_textures.size() >= kMaxCached)
                g_textures.clear();
            g_textures[key] = texture;
            return texture;
        }

        std::shared_ptr<const bozo::render::Texture> lookUp(const uint8_t *rdram, const R5900Context *ctx, uint32_t address)
        {
            address &= 0x1ffffffu;
            uint16_t flags;
            std::memcpy(&flags, rdram + address + 8, 2);
            const bool interleave = (flags & kStoredAsFields) &&
                                    ((gpWord(rdram, ctx, kFieldMode) & 0xff) || gpWord(rdram, ctx, kFullHeightMode));
            return cachedTexture(rdram, address, interleave);
        }

        struct Pending
        {
            std::shared_ptr<const bozo::render::Texture> texture;
            int32_t layer = 0;
            std::vector<bozo::render::Vertex> vertices;
            bool additive = false;
        };

        std::vector<Pending> g_pending, g_fontPending;
        Clip g_fontClip;

        void drawQuad(std::vector<Pending> &queue, const std::shared_ptr<const bozo::render::Texture> &texture, int32_t layer,
                      const Clip &clip, float x0, float y0, float x1, float y1, float u0, float v0, float u1, float v1,
                      uint32_t colour, bool additive = false)
        {
            const float left = std::max(x0, clip.x0), top = std::max(y0, clip.y0);
            const float right = std::min(x1, clip.x1), bottom = std::min(y1, clip.y1);
            if (left >= right || top >= bottom || x1 <= x0 || y1 <= y0)
                return;
            const float du = (u1 - u0) / (x1 - x0), dv = (v1 - v0) / (y1 - y0);
            const float ul = u0 + (left - x0) * du, ur = u0 + (right - x0) * du;
            const float vt = v0 + (top - y0) * dv, vb = v0 + (bottom - y0) * dv;
            const auto corner = [&](float x, float y, float u, float v) {
                bozo::render::Vertex vertex;
                vertex.x = kOriginX + x;
                vertex.y = kOriginY + y;
                vertex.u = u;
                vertex.v = v;
                vertex.rgba = colour;
                return vertex;
            };
            queue.push_back({texture, layer,
                             {corner(left, top, ul, vt), corner(right, top, ur, vt), corner(left, bottom, ul, vb),
                              corner(right, top, ur, vt), corner(right, bottom, ur, vb), corner(left, bottom, ul, vb)},
                             additive});
        }

        void textureDrawColor(uint8_t *rdram, R5900Context *ctx, Runtime *)
        {
            if (const auto texture = lookUp(rdram, ctx, getRegU32(ctx, 4))) {
                const float x = float(int32_t(getRegU32(ctx, 5))), y = float(int32_t(getRegU32(ctx, 6))) + 1.0f;
                drawQuad(g_pending, texture, int32_t(getRegU32(ctx, 7)), Clip{}, x, y, x + float(texture->width),
                         y + float(texture->height), 0, 0, 1, 1, getRegU32(ctx, 8));
            }
            ctx->pc = getRegU32(ctx, 31);
        }

        void textureDrawSuperColor(uint8_t *rdram, R5900Context *ctx, Runtime *)
        {
            if (const auto texture = lookUp(rdram, ctx, getRegU32(ctx, 4))) {
                const uint32_t stack = getRegU32(ctx, 29);
                const int32_t scroll = int32_t(gpWord(rdram, ctx, kScissorScroll));
                Clip clip;
                clip.x0 = float(std::max(int32_t(getRegU32(ctx, 9)), 0));
                clip.y0 = float(std::max(int32_t(getRegU32(ctx, 10)) - scroll, 0));
                clip.x1 = float(std::min(int32_t(getRegU32(ctx, 11)), region::width)) + 1.0f;
                clip.y1 = float(std::min(int32_t(guest<uint32_t>(rdram, stack)) - scroll, region::height - 1)) + 1.0f;
                const bool flipU = guest<int8_t>(rdram, stack + 8) != 0, flipV = guest<int8_t>(rdram, stack + 0x10) != 0;
                const float x = float(int32_t(getRegU32(ctx, 5))), y = float(int32_t(getRegU32(ctx, 6)));
                drawQuad(g_pending, texture, int32_t(getRegU32(ctx, 7)), clip, x, y, x + float(texture->width), y + float(texture->height),
                         flipU ? 1.0f : 0.0f, flipV ? 1.0f : 0.0f, flipU ? 0.0f : 1.0f, flipV ? 0.0f : 1.0f, getRegU32(ctx, 8));
            }
            ctx->pc = getRegU32(ctx, 31);
        }

        std::shared_ptr<const bozo::render::Texture> haloMask(const bozo::render::Texture &texture, uint8_t threshold)
        {
            const uint64_t key = texture.key ^ 0x48414c4f00000000ull ^ (uint64_t(threshold) << 8);
            if (const auto found = g_textures.find(key); found != g_textures.end())
                return found->second;
            auto mask = std::make_shared<bozo::render::Texture>();
            mask->key = key;
            mask->version = 1;
            mask->width = texture.width;
            mask->height = texture.height;
            mask->rgba.reserve(texture.rgba.size());
            for (const uint32_t pixel : texture.rgba) {
                const uint32_t alpha = pixel >> 24;
                mask->rgba.push_back((alpha > threshold ? alpha << 24 : 0) | 0x00808080u);
            }
            if (g_textures.size() >= kMaxCached)
                g_textures.clear();
            g_textures[key] = mask;
            return mask;
        }

        void textureDrawColorSpecialHalo(uint8_t *rdram, R5900Context *ctx, Runtime *)
        {
            const uint32_t colour = getRegU32(ctx, 8) & 0xffffffu;
            const uint32_t stack = getRegU32(ctx, 29);
            const uint32_t address = getRegU32(ctx, 4);
            const int32_t layer = int32_t(getRegU32(ctx, 7));
            const float x = float(int32_t(getRegU32(ctx, 5))), y = float(int32_t(getRegU32(ctx, 6)));
            ctx->pc = getRegU32(ctx, 31);
            if (!colour)
                return;
            const auto texture = lookUp(rdram, ctx, address);
            if (!texture)
                return;
            const int32_t scroll = int32_t(gpWord(rdram, ctx, kScissorScroll));
            Clip clip;
            clip.x0 = float(std::max(int32_t(getRegU32(ctx, 10)), 0));
            clip.y0 = float(std::max(int32_t(getRegU32(ctx, 11)) - scroll, 0));
            clip.x1 = float(std::min(int32_t(guest<uint32_t>(rdram, stack)), region::width - 1)) + 1.0f;
            clip.y1 = float(std::min(int32_t(guest<uint32_t>(rdram, stack + 8)) - scroll, region::height - 1)) + 1.0f;
            const auto mask = haloMask(*texture, uint8_t(getRegU32(ctx, 9)));
            drawQuad(g_pending, mask, layer, clip, x, y, x + float(texture->width), y + float(texture->height),
                     0, 0, 1, 1, 0x80000000u | colour, true);
        }

        void textureDrawFloat(uint8_t *rdram, R5900Context *ctx, Runtime *)
        {
            // The float draw uses consecutive texture rows even when the field flag is set.
            if (const auto texture = cachedTexture(rdram, getRegU32(ctx, 4) & 0x1ffffffu, false)) {
                const float x = ctx->f[12], y = ctx->f[13];
                drawQuad(g_pending, texture, int32_t(getRegU32(ctx, 5)), Clip{}, x, y, x + float(texture->width) * ctx->f[14],
                         y + float(texture->height) * ctx->f[15], 0, 0, 1, 1, getRegU32(ctx, 6));
            }
            ctx->pc = getRegU32(ctx, 31);
        }

        void rectangleDraw(uint8_t *, R5900Context *ctx, Runtime *)
        {
            const float x0 = float(int32_t(getRegU32(ctx, 4))), y0 = float(int32_t(getRegU32(ctx, 5)));
            const float x1 = float(int32_t(getRegU32(ctx, 6))), y1 = float(int32_t(getRegU32(ctx, 7)));
            drawQuad(g_pending, nullptr, int32_t(getRegU32(ctx, 8)), Clip{}, x0, y0, x1, y1, 0, 0, 0, 0, getRegU32(ctx, 9));
            ctx->pc = getRegU32(ctx, 31);
        }

        void fontEnd(uint8_t *rdram, R5900Context *ctx, Runtime *)
        {
            if (!(gpWord(rdram, ctx, kFontsSkipped) & 0xff))
                g_pending.insert(g_pending.end(), g_fontPending.begin(), g_fontPending.end());
            g_fontPending.clear();
            g_fontClip = Clip{};
            ctx->pc = getRegU32(ctx, 31);
        }

        void fontScissor(uint8_t *, R5900Context *ctx, Runtime *)
        {
            g_fontClip.x0 = float(int32_t(getRegU32(ctx, 4)));
            g_fontClip.y0 = float(int32_t(getRegU32(ctx, 5)));
            g_fontClip.x1 = float(int32_t(getRegU32(ctx, 6))) + 1.0f;
            g_fontClip.y1 = float(int32_t(getRegU32(ctx, 7))) + 1.0f;
            ctx->pc = getRegU32(ctx, 31);
        }

        int32_t glyphOf(const uint8_t *rdram, uint32_t font, uint16_t character)
        {
            if (character < 0x100) {
                const int16_t mapped = guest<int16_t>(rdram, font + 0x14 + character * 2u);
                return mapped >= 0 ? mapped : guest<uint16_t>(rdram, font + 0x6e);
            }
            const int32_t count = guest<int16_t>(rdram, font);
            const uint32_t table = guest<uint32_t>(rdram, font + 8);
            for (int32_t i = 0; i < count; ++i)
                if (guest<uint16_t>(rdram, table + uint32_t(i) * 16u) == character)
                    return i;
            return 0;
        }

        float kerning(const uint8_t *rdram, uint32_t font, int32_t first, int32_t previous, int32_t glyph)
        {
            const uint32_t table = guest<uint32_t>(rdram, font + 0xc);
            for (uint32_t record = table + uint32_t(first) * 6u; guest<uint16_t>(rdram, record + 2) == uint16_t(glyph); record += 6u)
                if (guest<uint16_t>(rdram, record) == uint16_t(previous))
                    return float(guest<int16_t>(rdram, record + 4)) * 0.5f;
            return 0.0f;
        }

        void fontPrint(uint8_t *rdram, R5900Context *ctx, Runtime *)
        {
            ctx->pc = getRegU32(ctx, 31);
            const int32_t top = int32_t(getRegU32(ctx, 5));
            uint32_t text = getRegU32(ctx, 6);
            uint32_t left = getRegU32(ctx, 7);
            if (uint32_t(top + 0x64) >= 0x385u || !left)
                return;
            const uint32_t font = gpWord(rdram, ctx, kCurrentFont);
            const auto texture = lookUp(rdram, ctx, guest<uint32_t>(rdram, font + 0x10));
            if (!texture)
                return;
            const int32_t layer = int32_t(gpWord(rdram, ctx, kFontLayer));
            const uint32_t table = guest<uint32_t>(rdram, font + 8);
            const uint32_t colour = gpWord(rdram, ctx, kFontColour);
            const float width = float(texture->width), height = float(texture->height);
            float x = float(int32_t(getRegU32(ctx, 4)));
            int32_t previous = -1;
            for (uint16_t c; left && (c = guest<uint16_t>(rdram, text)) != 0; --left, text += 2) {
                if (c == '\n') {
                    previous = kNoGlyph;
                    continue;
                }
                const int32_t glyph = glyphOf(rdram, font, c);
                if (glyph <= 0) {
                    x += float(guest<int16_t>(rdram, table + 0xc));
                    previous = glyph;
                    continue;
                }
                const uint32_t record = table + uint32_t(glyph) * 16u;
                const int32_t u0 = guest<int16_t>(rdram, record + 2), v0 = guest<int16_t>(rdram, record + 6);
                const int32_t u1 = guest<int16_t>(rdram, record + 4), v1 = guest<int16_t>(rdram, record + 8);
                const int32_t first = guest<int16_t>(rdram, record + 0xe);
                if (first >= 0)
                    x += kerning(rdram, font, first, previous, glyph);
                const float y = float(top + guest<int16_t>(rdram, record + 0xa));
                uint32_t tint = colour;
                if (uint32_t(glyph - 0x5b) < 0xeu) {
                    const uint32_t alpha = gpWord(rdram, ctx, kFontAlpha);
                    tint = (alpha == 0xffffffffu ? colour >> 24 : alpha) << 24 | 0x606060u;
                }
                drawQuad(g_fontPending, texture, layer, g_fontClip, x, y, x + float(u1 - u0), y + float(v1 - v0), float(u0) / width, float(v0) / height,
                         float(u1) / width, float(v1) / height, tint);
                x += float(guest<int16_t>(rdram, record + 0xc));
                previous = glyph;
            }
        }
    }

    namespace
    {
        bozo::render::Material materialFor(const Pending &pending)
        {
            bozo::render::Material material;
            material.blend = bozo::render::Material::Blend::Alpha;
            if (pending.texture) {
                material.tex0 = pending.texture->key;
                material.alphaTest = true;
                material.alphaRef = 1;
                if (pending.additive)
                    material.blend = bozo::render::Material::Blend::Additive;
            } else {
                material.textured = false;
                material.directColour = true;
            }
            material.depthTest = false;
            material.depthWrite = false;
            material.clampU = material.clampV = true;
            return material;
        }

        // The present pass multiplies the frame by the screen colour (0x80 is unchanged): fades to black and flashes.
        void fade(const uint8_t *rdram, const R5900Context *ctx)
        {
            float level = 0.0f;
            for (const int32_t offset : {kScreenRed, kScreenGreen, kScreenBlue})
                level += float(int32_t(gpWord(rdram, ctx, offset))) / (3.0f * 128.0f);
            if (std::fabs(level - 1.0f) < 0.005f)
                return;
            bozo::render::Material material;
            material.textured = false;
            material.depthTest = false;
            material.depthWrite = false;
            uint32_t colour;
            if (level < 1.0f) {
                material.blend = bozo::render::Material::Blend::DestinationBySource;
                colour = uint32_t(std::clamp(level, 0.0f, 1.0f) * 128.0f) << 24;
            } else {
                material.blend = bozo::render::Material::Blend::Additive;
                colour = uint32_t(std::clamp(level - 1.0f, 0.0f, 1.0f) * 128.0f) << 24 | 0x808080u;
            }
            const auto corner = [&](float x, float y) {
                bozo::render::Vertex vertex;
                vertex.x = kOriginX + x;
                vertex.y = kOriginY + y;
                vertex.rgba = colour;
                return vertex;
            };
            const float margin = (region::width / 2.0f) * (con::widescreen::extent() - 1.0f), left = -margin, right = float(region::width) + margin;
            const bozo::render::Vertex quad[6] = {corner(left, 0), corner(right, 0), corner(left, region::height),
                                                  corner(right, 0), corner(right, region::height), corner(left, region::height)};
            bozo::render::Renderer::instance().drawOverlay(material, quad, 6u, nullptr);
        }
    }

    void showStartup(const uint8_t *rdram)
    {
        std::vector<Pending> halves;
        float y = 0;
        for (const uint32_t address : {0x01e00000u, 0x01e8c100u}) {
            if (guest<uint16_t>(rdram, address) != 640 || guest<uint16_t>(rdram, address + 2) != 224)
                return;
            auto texture = cachedTexture(rdram, address, false);
            if (!texture)
                return;
            drawQuad(halves, texture, 0, Clip{0, 0, 640, 448}, 0, y, 640, y + 224, 0, 0, 1, 1, 0x80808080u);
            y += 224;
        }

        auto &renderer = bozo::render::Renderer::instance();
        for (const auto &half : halves) {
            bozo::render::Material material;
            material.tex0 = half.texture->key;
            material.blend = bozo::render::Material::Blend::Opaque;
            material.clampU = material.clampV = true;
            renderer.drawOverlay(material, half.vertices.data(), uint32_t(half.vertices.size()), half.texture);
        }
        renderer.publishOverlay({kOriginX, kOriginY, 640, 448});
    }

    void prepareFrame(const uint8_t *rdram, const R5900Context *ctx)
    {
        if (int32_t(gpWord(rdram, ctx, kDisplayBlank)) > 0)
            g_pending.clear();
        // drawAddToList puts a 2D packet at the front of its layer's list: last queued, first drawn.
        std::reverse(g_pending.begin(), g_pending.end());
        std::stable_sort(g_pending.begin(), g_pending.end(), [](const Pending &a, const Pending &b) { return a.layer < b.layer; });
    }

    void submitBelow(int32_t layer)
    {
        // The world pass uses twice the horizontal units and an origin at the screen center.
        constexpr float toWorld[16] = {2, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, -4096, -2048, 0, 1};
        auto &renderer = bozo::render::Renderer::instance();
        auto it = g_pending.begin();
        while (it != g_pending.end() && it->layer < layer) {
            renderer.draw(materialFor(*it), toWorld, it->vertices.data(), uint32_t(it->vertices.size()), it->texture);
            ++it;
        }
        g_pending.erase(g_pending.begin(), it);
    }

    void endFrame(const uint8_t *rdram, const R5900Context *ctx)
    {
        auto &renderer = bozo::render::Renderer::instance();
        for (const Pending &pending : g_pending)
            renderer.drawOverlay(materialFor(pending), pending.vertices.data(), uint32_t(pending.vertices.size()), pending.texture);
        g_pending.clear();
        fade(rdram, ctx);
        bozo::render::Screen screen;
        const float extent = con::widescreen::extent();
        screen.originX = kOriginX - (region::width / 2.0f) * (extent - 1.0f);
        screen.originY = kOriginY;
        screen.width = float(region::width) * extent;
        screen.height = region::height;
        renderer.publishOverlay(screen);
    }

    std::shared_ptr<const bozo::render::Texture> texture(const uint8_t *rdram, const R5900Context *ctx, uint32_t address)
    {
        return lookUp(rdram, ctx, address);
    }

    void queue(int32_t layer, std::shared_ptr<const bozo::render::Texture> texture, std::vector<bozo::render::Vertex> triangles,
               const Clip &clip)
    {
        using bozo::render::Vertex;
        const auto mix = [](const Vertex &a, const Vertex &b, float t) {
            Vertex out = a;
            out.x = a.x + (b.x - a.x) * t;
            out.y = a.y + (b.y - a.y) * t;
            out.u = a.u + (b.u - a.u) * t;
            out.v = a.v + (b.v - a.v) * t;
            out.rgba = 0;
            for (uint32_t k = 0; k < 32; k += 8) {
                const float ca = float((a.rgba >> k) & 0xffu), cb = float((b.rgba >> k) & 0xffu);
                out.rgba |= uint32_t(std::lround(ca + (cb - ca) * t)) << k;
            }
            return out;
        };
        const auto cut = [&](std::vector<Vertex> &polygon, auto inside, auto crossing) {
            std::vector<Vertex> out;
            for (size_t i = 0; i < polygon.size(); ++i) {
                const Vertex &a = polygon[i], &b = polygon[(i + 1) % polygon.size()];
                if (inside(a))
                    out.push_back(a);
                if (inside(a) != inside(b))
                    out.push_back(mix(a, b, crossing(a, b)));
            }
            polygon = std::move(out);
        };
        std::vector<Vertex> kept;
        for (size_t t = 0; t + 2 < triangles.size(); t += 3) {
            std::vector<Vertex> polygon(triangles.begin() + std::ptrdiff_t(t), triangles.begin() + std::ptrdiff_t(t + 3));
            cut(polygon, [&](const Vertex &v) { return v.x >= clip.x0; }, [&](const Vertex &a, const Vertex &b) { return (clip.x0 - a.x) / (b.x - a.x); });
            cut(polygon, [&](const Vertex &v) { return v.x <= clip.x1; }, [&](const Vertex &a, const Vertex &b) { return (clip.x1 - a.x) / (b.x - a.x); });
            cut(polygon, [&](const Vertex &v) { return v.y >= clip.y0; }, [&](const Vertex &a, const Vertex &b) { return (clip.y0 - a.y) / (b.y - a.y); });
            cut(polygon, [&](const Vertex &v) { return v.y <= clip.y1; }, [&](const Vertex &a, const Vertex &b) { return (clip.y1 - a.y) / (b.y - a.y); });
            for (size_t i = 1; i + 1 < polygon.size(); ++i)
                for (const Vertex *v : {&polygon[0], &polygon[i], &polygon[i + 1]}) {
                    kept.push_back(*v);
                    kept.back().x += kOriginX;
                    kept.back().y += kOriginY;
                }
        }
        if (!kept.empty())
            g_pending.push_back({std::move(texture), layer, std::move(kept)});
    }

    void install(bozo::port::Registry &runtime)
    {
        runtime.registerFunction(kTextureDrawColor, &textureDrawColor);
        runtime.registerFunction(kTextureDrawColorSpecialHalo, &textureDrawColorSpecialHalo);
        runtime.registerFunction(kFontPrint, &fontPrint);
        runtime.registerFunction(kFontScissor, &fontScissor);
        runtime.registerFunction(kFontEnd, &fontEnd);
        runtime.registerFunction(kTextureDrawSuperColor, &textureDrawSuperColor);
        runtime.registerFunction(kTextureDrawFloat, &textureDrawFloat);
        runtime.registerFunction(kRectangleDraw, &rectangleDraw);
    }

    void stateLoaded()
    {
        g_pending.clear();
        g_fontPending.clear();
        g_textures.clear();
    }
}
