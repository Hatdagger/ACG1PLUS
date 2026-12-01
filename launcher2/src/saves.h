/* LOAD GAME (ladder 0.3): the Project Phantasma saves on memory card 1, read
 * straight from the card file the game uses ("Memory Card/card1.mcd"), so the
 * player picks one here and the game starts in the hub with it loaded
 * (game/acg_quick_start.c does the loading). Nothing is written. */
#pragma once

#include <filesystem>
#include <string>
#include <vector>

namespace saves {

namespace fs = std::filesystem;

struct Save {
    std::string file;      /* its name on the card, e.g. BASLUS-00670A */
    std::string ac, pilot; /* as typed in the game */
    unsigned    credits = 0;
};

/* Memory card 1's file. */
fs::path card_file();
/* The saves on it that the game's own LOAD would accept, by file name.
 * *card_ok (optional): false when there is no card file yet or it can't be read. */
std::vector<Save> list(bool* card_ok);

} /* namespace saves */
