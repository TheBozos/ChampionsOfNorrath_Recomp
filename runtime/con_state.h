// Save states: CoN's own section (BozoEngine/docs/save-states.md).
#pragma once

#include "con_region.h"
#include "bozo/state.h"

#include <string>

namespace con
{
    constexpr const char *kGameTag = region::tag;

    void state(bozo::state::Archive &a);
    std::string unsaveable();
}
