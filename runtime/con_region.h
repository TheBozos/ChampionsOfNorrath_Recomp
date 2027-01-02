#pragma once

#include <cstdint>

namespace con::region
{
#ifdef CON_EUROPE
#include "con_addresses.h"
    inline constexpr bool europe = true;
    inline constexpr char title[] = "Champions of Norrath (Europe)";
#else
    inline constexpr bool europe = false;
    inline constexpr char title[] = "Champions of Norrath (USA)";
    inline constexpr char boot[] = "SLUS_205.65";
    inline constexpr char tag[] = "SLUS-20565";
    inline constexpr int32_t gp = 0x4879f0;
    constexpr uint32_t address(uint32_t usa) { return usa; }
#endif

    inline constexpr int width = europe ? 512 : 640;
    inline constexpr int height = europe ? 512 : 448;
    inline constexpr unsigned refresh = europe ? 50 : 60;

    constexpr int32_t offset(int32_t usa)
    {
        return int32_t(address(0x4879f0 + usa)) - gp;
    }
}
