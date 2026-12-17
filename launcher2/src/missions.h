/* MISSION SELECT (free play): every mission the recomp can play, by game, so
 * the player can start any of them straight away, away from the story.
 *
 * Phantasma's missions come from the disc and are always there. Master of
 * Arena's and AC1's come from their packs in RecompData/content/ (made on the
 * player's PC from their own disc by tools/moaimport and tools/ac1import; never
 * shipped): a mission is ready when its pack lists its code and map files, the
 * same names the game's loader asks for (game/acg_mission_files.c). Nothing
 * here is game data: only the names and numbers the research docs give.
 *
 * The game side is game/acg_quick_start.c (ACG1PLUS_START=mission). */
#pragma once

#include <filesystem>
#include <string>
#include <vector>

namespace missions {

namespace fs = std::filesystem;

enum Game { PHANTASMA = 0, MASTER_OF_ARENA, ARMORED_CORE, GAME__COUNT };

struct Mission {
    Game        game;
    int         number;      /* the game's own mission number (AC1: its slot) */
    int         engine;      /* engine number the recomp runs it as */
    std::string name;
    bool        ready = false;
    std::string why;         /* when not ready: in plain words */
};

const char* game_name(Game g);
const char* game_short(Game g);

/* Every mission of the three games, with whether it can be played now.
 * content: the folder of the packs (RecompData/content). Read each call. */
std::vector<Mission> list(const fs::path& content);

/* What a game's pack says, in one line ("ready: 44 missions", "no pack yet"). */
std::string pack_status(const std::vector<Mission>& all, Game g);

} /* namespace missions */
