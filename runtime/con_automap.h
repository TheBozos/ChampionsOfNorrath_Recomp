#pragma once

#include <cstdint>

namespace con::automap
{
    struct Cell
    {
        uint8_t tile, flags;

        constexpr uint32_t column() const { return tile & 31u; }
        constexpr uint32_t row() const { return flags & 15u; }
        constexpr uint32_t orientation() const { return tile >> 5; }
        constexpr uint32_t alpha() const { return flags & 0xf0u; }
    };
    static_assert(sizeof(Cell) == 2);
}
