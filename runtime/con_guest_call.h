#pragma once

#include "bozo/context.h"

#include <array>
#include <cstdint>
#include <vector>

struct Runtime;

namespace con::guestcall
{
    struct Request
    {
        uint32_t address = 0;
        std::array<uint32_t, 8> integers{};
        std::array<float, 4> floats{};
        std::array<std::vector<uint8_t>, 8> blobs;
    };

    struct Result
    {
        bool found = false;
        uint32_t value = 0;
        float real = 0.0f;
    };

    void request(std::vector<Request> requests);
    std::vector<Result> take();
    void frame(uint8_t *rdram, R5900Context *ctx, Runtime *rt);
}
