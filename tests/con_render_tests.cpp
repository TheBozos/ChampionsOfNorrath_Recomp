#include "con_automap.h"
#include "con_lights.h"

#include <cstdio>

namespace
{
    using con::automap::Cell;
    constexpr Cell rotated{0xb3, 0x6a};
    static_assert(rotated.column() == 19 && rotated.row() == 10);
    static_assert(rotated.orientation() == 5 && rotated.alpha() == 0x60);
    static_assert(Cell{0xe0, 0x0f}.alpha() == 0);
    static_assert(Cell{0x1f, 0xf0}.orientation() == 0);
}

int main()
{
    using namespace con::lights;
    ChunkLights fire;
    fire.position[0] = {0, 0, 1};
    fire.reach[0] = 4;
    fire.falloff[0] = -0.5f;
    fire.floor[0] = 0;
    fire.colour[0] = {133, 80, 0, -50};
    const std::vector<Vec3> positions{{0, 0, 0}, {0, 0, -2}};
    const std::vector<Vec3> normals(2, {0, 0, 127});
    std::vector<uint32_t> colours;
    shade(fire, positions, normals, true, colours);
    if (colours != std::vector<uint32_t>{0x8080d0ffu, 0x80808080u}) {
        std::puts("Fire should brighten the ground without changing cutout coverage");
        return 1;
    }
    shade(fire, positions, normals, false, colours);
    if (colours != std::vector<uint32_t>{0x4e80d0ffu, 0x80808080u}) {
        std::puts("Materials without an alpha test should retain the light's fourth channel");
        return 1;
    }
}
