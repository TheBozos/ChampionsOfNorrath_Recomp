#include "con_cheats_tab.h"

#include "con_cheats.h"

#include "bozo/app/settings_tabs.h"

#include <imgui.h>

#include <cstdio>
#include <cstdlib>

namespace con::cheats
{
    namespace
    {
        void launchValue(const char *variable)
        {
            const char *value = std::getenv(variable);
            if (value && *value)
            {
                ImGui::SameLine();
                ImGui::TextDisabled("(%s=%s at launch)", variable, value);
            }
        }

        void draw()
        {
            ImGui::TextDisabled("Not saved: off at each launch unless a CON_ variable turns one on.");

            bool on = invulnerable();
            if (ImGui::Checkbox("Invulnerable", &on))
                setInvulnerable(on);
            launchValue("CON_INVULNERABLE");
            ImGui::TextDisabled("The game's own god mode: every player's damage is dropped, falls included.");

            on = debugMenu();
            if (ImGui::Checkbox("The game's debug pause menu", &on))
                setDebugMenu(on);
            launchValue("CON_DEBUG_MENU");
            ImGui::TextDisabled("Start+L2+R2 while playing opens the developers' menu: level warp, invulnerability.");

            on = oneHitKill();
            if (ImGui::Checkbox("One-hit kill", &on))
                setOneHitKill(on);
            launchValue("CON_ONE_HIT_KILL");
            ImGui::TextDisabled("A monster a player hits (spells and arrows too) dies of it. Critters, props and containers are left alone.");

            ImGui::SeparatorText("Players");
            const uint32_t count = playerCount();
            uint32_t mana = infiniteMana();
            ImGui::TextUnformatted("Infinite mana");
            for (uint32_t i = 0; i < kPlayers; ++i)
            {
                ImGui::SameLine(i == 0 ? 160.0f : 0.0f);
                bool player = mana >> i & 1u;
                char name[8];
                std::snprintf(name, sizeof(name), "%uP", i + 1);
                if (ImGui::Checkbox(name, &player))
                    mana = player ? mana | 1u << i : mana & ~(1u << i);
            }
            setInfiniteMana(mana);
            launchValue("CON_INFINITE_MANA");

            static int s_gold = 10000, s_experience = 10000;
            ImGui::SetNextItemWidth(140.0f);
            ImGui::InputInt("##gold", &s_gold, 1000, 10000);
            ImGui::SameLine();
            if (ImGui::Button("Give gold") && count)
                giveGold(s_gold);
            ImGui::SetNextItemWidth(140.0f);
            ImGui::InputInt("##experience", &s_experience, 1000, 10000);
            ImGui::SameLine();
            if (ImGui::Button("Give experience") && count && s_experience > 0)
                giveExperience(s_experience);
            ImGui::TextDisabled("To every player; experience through the game's own level-ups.");

            for (uint32_t i = 0; i < count; ++i)
            {
                const PlayerStats s = stats(i);
                if (s.present)
                    ImGui::Text("%uP: level %u (%d experience), health %.0f of %.0f, mana %.0f of %.0f, gold %d", i + 1, s.level,
                                s.experience, s.health, s.healthMax, s.mana, s.manaMax, s.gold);
            }

            ImGui::SeparatorText("Level warp");
            const std::vector<std::string> list = levels();
            static int s_level = 0;
            if (s_level >= static_cast<int>(list.size()))
                s_level = 0;
            const std::string current = level();
            ImGui::Text("Now in %s", current.empty() ? "(none)" : current.c_str());
            ImGui::SetNextItemWidth(200.0f);
            if (ImGui::BeginCombo("##level", list.empty() ? "" : list[s_level].c_str()))
            {
                for (int i = 0; i < static_cast<int>(list.size()); ++i)
                    if (ImGui::Selectable(list[i].c_str(), i == s_level))
                        s_level = i;
                ImGui::EndCombo();
            }
            ImGui::SameLine();
            if (ImGui::Button("Warp") && !list.empty())
                warp(list[s_level]);
            launchValue("CON_WARP");
            ImGui::TextDisabled("The game's own level change, from wherever the players are.");
        }
    }

    void installTab() { bozo::app::ui::registerTab("Cheats", &draw); }
}
