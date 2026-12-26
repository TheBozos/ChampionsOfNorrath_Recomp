#include "bozo/libs/mc.h"

#include <cstdio>
#include <filesystem>

int main()
{
    namespace fs = std::filesystem;
    const auto root = fs::current_path() / "CoN test card";
    if (!fs::create_directory(root))
    {
        std::fprintf(stderr, "Cannot create a fresh test card in %s\n", root.string().c_str());
        return 1;
    }

    const std::string folder = "BASLUS-20565";
    const std::string slot = folder + "/BASLUS-20565_slot0";
    const std::vector<uint8_t> data{0, 1, 0xff, 0x0a};
    bozo::libs::McCard writer;
    writer.format(root.string() + "/mc0", {});
    writer.create(folder, true, {});
    writer.changed(folder);
    writer.create(slot, false, {}).data = data;
    writer.changed(slot);

    bozo::libs::McCard reader;
    reader.format(root.string() + "/mc0", {});
    const auto *entry = reader.find(slot);
    const bool restored = reader.exists(folder) && entry && !entry->directory && entry->data == data;
    fs::remove_all(root);
    if (!restored)
        std::fprintf(stderr, "The reopened card lost %s\n", slot.c_str());
    return restored ? 0 : 1;
}
