/* MISSION SELECT (free play): see missions.h.
 *
 * Names and numbers: Phantasma docs/research/mapping/scenario.md §4b (stock
 * missions 0-16, engine number = slot), Master of Arena
 * docs/research/missions/moa/specs (missions 0-19, engine number = 20 + n,
 * game/acg_mission_files.h), AC1 docs/research/ac1/content.md (slots 1-49,
 * engine number = 50 + slot; the "omitted" slots 16, 29 and 39 have no files,
 * slot 0 is a placeholder and slot 50 runs engine mission 60, an AC Battle
 * already listed as slot 27). */
#include "missions.h"

#include "platform.h"

#include <cstdio>
#include <cstring>
#include <set>

namespace missions {

namespace {

const char* const kPhantasma[] = {
    "Infiltrate Amber Base", "Search and Destroy", "Rescue the Allies", "Raid the Laboratory",
    "Disrupt Shipping Lanes", "Capture the VIP", "Protect the VIP", "Destroy Main Facility",
    "Confrontation", "Search the Facility", "The Final Battle", "The Underground Maze",
    "Disrupt Military Units", "Destroy Receiving Base", "Destroy the Detachment", "Intercept Enemy Units",
    "Destroy Secret Base",
};

const char* const kMasterOfArena[] = {
    "Eliminate Fugitive", "Defend Submarine", "Destroy Berserk MTs", "Destroy Cannon",
    "Recover Meteorite", "Enemy Fortress", "Assist Marine Lab", "Retrieve Secret Files",
    "Cavern Invasion", "Enter Abandoned Mine", "Board Spaceship", "Attack Terrorists",
    "Assist MTs", "Assault Transports", "Attack Chrome HQ", "Destroy Giant Tank",
    "Eliminate Intruders", "Defend Laboratory", "Enter Factory", "Final Mission",
};

/* AC1 slots 0-49; null = not a mission (placeholder or omitted, no files). */
const char* const kArmoredCore[] = {
    nullptr, "Stop Terrorist Threat", "Remove Gun Emplacement", "Rescue Survey Team",
    "Terrorist Pursuit", "Worker Robot Removal", "Secret Factory Recon", "Exterminate Organisms",
    "Guard Freight Train", "Destroy Fuel Depot", "Prototype MT Test", "Guard Airplane",
    "Stop Gas Exposure", "Prototype MT Test", "Repulse Enemy Attack", "Exterminate Organisms",
    nullptr, "Guard Wharf Warehouse", "Remove Base Occupants", "Destroy Space Catapult",
    "Destroy Base Generator", "Mop Up Chrome Remnants", "Destroy \"Justice\"", "Chrome Uprising",
    "Destroy Plus Escapee", "Destroy Intruders", "Destroy Plane Computer", "AC Battle",
    "Attack Urban Center", nullptr, "Eliminate Squatters", "Eliminate Squatters",
    "Destroy Unknown MTs", "Rescue Transport Truck", "Eliminate Strikers", "Stop Security MTs",
    "Stop Gang, \"Dark Soul\"", "Reclaim Oil Facility", "Recover Capsules", nullptr,
    "Guard Factory Entrance", "Capture Space Station", "Release Organisms", "Retake Air Cleaner",
    "Kill \"Struggle\" Leader", "Stop Security MT", "Destroy Base Computer", "Mop Up Chrome Remnants",
    "Destroy Floating Mines", "Destruction of Ravens",
};

/* A pack's file names, if its pack.txt has the right first line. */
struct Pack { bool found = false, ok = false; std::set<std::string> files; };

Pack read_pack(const fs::path& dir, const char* format) {
    Pack p;
    FILE* f = plat::open_file(dir / "pack.txt", "rb");
    if (!f) return p;
    p.found = true;
    char line[512];
    if (std::fgets(line, sizeof line, f) && std::strncmp(line, format, std::strlen(format)) == 0) {
        p.ok = true;
        while (std::fgets(line, sizeof line, f)) {
            char name[128];
            if (std::sscanf(line, "%127s", name) == 1) p.files.insert(name);
        }
    }
    std::fclose(f);
    return p;
}

std::string file_for(int entry) {
    char b[32];
    std::snprintf(b, sizeof b, "a2-e%03d.bin", entry);
    return b;
}

void add_packed(std::vector<Mission>& out, Game g, int number, int engine, const char* name, const Pack& p,
                const char* tool) {
    Mission m{ g, number, engine, name };
    if (!p.found) m.why = std::string("No pack yet: run ") + tool + " to make it from your disc.";
    else if (!p.ok) m.why = "The pack is from another version. Make it again.";
    else if (!p.files.count(file_for(5 * engine)) || !p.files.count(file_for(5 * engine + 4)) ||
             !p.files.count("a2-e200.bin"))
        m.why = "Not converted yet: the pack has no files for it.";
    else m.ready = true;
    out.push_back(m);
}

} /* namespace */

const char* game_name(Game g) {
    switch (g) {
        case PHANTASMA: return "PROJECT PHANTASMA";
        case MASTER_OF_ARENA: return "MASTER OF ARENA";
        default: return "ARMORED CORE";
    }
}

const char* game_short(Game g) {
    switch (g) {
        case PHANTASMA: return "PP";
        case MASTER_OF_ARENA: return "MOA";
        default: return "AC1";
    }
}

std::vector<Mission> list(const fs::path& content) {
    std::vector<Mission> out;
    for (int i = 0; i < (int)(sizeof kPhantasma / sizeof kPhantasma[0]); ++i) {
        Mission m{ PHANTASMA, i, i, kPhantasma[i] };
        m.ready = true;   /* from the disc */
        out.push_back(m);
    }
    const Pack moa = read_pack(content / "moa", "acg1plus-moa-pack 1");
    for (int i = 0; i < (int)(sizeof kMasterOfArena / sizeof kMasterOfArena[0]); ++i)
        add_packed(out, MASTER_OF_ARENA, i, 20 + i, kMasterOfArena[i], moa, "tools/moaimport");
    const Pack ac1 = read_pack(content / "ac1", "acg1plus-ac1-pack 1");
    for (int i = 0; i < (int)(sizeof kArmoredCore / sizeof kArmoredCore[0]); ++i)
        if (kArmoredCore[i]) add_packed(out, ARMORED_CORE, i, 50 + i, kArmoredCore[i], ac1, "tools/ac1import");
    return out;
}

std::string pack_status(const std::vector<Mission>& all, Game g) {
    int n = 0, ready = 0;
    std::string why;
    for (const Mission& m : all) {
        if (m.game != g) continue;
        ++n;
        if (m.ready) ++ready;
        else if (why.empty()) why = m.why;
    }
    char b[96];
    if (g == PHANTASMA) std::snprintf(b, sizeof b, "FROM YOUR DISC: %d MISSIONS", n);
    else if (ready == 0 && why.rfind("No pack", 0) == 0) std::snprintf(b, sizeof b, "NO PACK YET");
    else if (ready == 0 && why.rfind("The pack is", 0) == 0) std::snprintf(b, sizeof b, "PACK OUT OF DATE");
    else std::snprintf(b, sizeof b, "PACK: %d OF %d MISSIONS READY", ready, n);
    return b;
}

} /* namespace missions */
