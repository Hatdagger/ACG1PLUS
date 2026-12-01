#include "saves.h"

#include <algorithm>
#include <cstdio>
#include <cstring>

#include "platform.h"
#include "setup.h"

namespace saves {

namespace {

/* Phantasma's save (docs/research/mapping/direct-starts.md §6): "SC" header;
 * the word at +512 is the plain sum of the 3,288 bytes from +560. */
const size_t kSaveBytes = 3968, kSumAt = 512, kSumFrom = 560, kSumBytes = 3288;
const size_t kCredits = 576, kAcName = 580, kPilotName = 598;
const char   kPrefix[] = "BASLUS-00670";

bool save_ok(const unsigned char* b) {
    if (b[0] != 'S' || b[1] != 'C') return false;
    unsigned long sum = 0;
    for (size_t i = 0; i < kSumBytes; ++i) sum = (sum + b[kSumFrom + i]) & 0xFFFFFFFFul;
    const unsigned long want = (unsigned long)b[kSumAt] | (unsigned long)b[kSumAt + 1] << 8 |
                               (unsigned long)b[kSumAt + 2] << 16 | (unsigned long)b[kSumAt + 3] << 24;
    return sum == want;
}

/* Names are two bytes a character (Shift-JIS), ended by '>' or a zero.
 * Full-width letters, digits and a few symbols become their plain twins;
 * anything else shows as '?'. */
std::string name(const unsigned char* p) {
    std::string out;
    for (int i = 0; i < 9; ++i) {
        const unsigned hi = p[2 * i], lo = p[2 * i + 1];
        if (hi == 0 || hi == '>') break;
        char c = '?';
        if (hi >= 0x20 && hi < 0x7F) c = (char)hi;
        else if (hi == 0x82 && lo >= 0x4F && lo <= 0x58) c = (char)('0' + (lo - 0x4F));
        else if (hi == 0x82 && lo >= 0x60 && lo <= 0x79) c = (char)('A' + (lo - 0x60));
        else if (hi == 0x82 && lo >= 0x81 && lo <= 0x9A) c = (char)('A' + (lo - 0x81));
        else if (hi == 0x81 && lo == 0x40) c = ' ';
        else if (hi == 0x81 && lo == 0x44) c = '.';
        else if (hi == 0x81 && lo == 0x5B) c = '-';
        else if (hi == 0x81 && lo == 0x49) c = '!';
        else if (hi == 0x81 && lo == 0x48) c = '?';
        out.push_back(c);
    }
    while (!out.empty() && out.back() == ' ') out.pop_back();
    return out;
}

} /* namespace */

fs::path card_file() { return setup::paths().root / "Memory Card" / "card1.mcd"; }

std::vector<Save> list(bool* card_ok) {
    std::vector<Save> out;
    if (card_ok) *card_ok = false;
    /* A raw 128 KB card image: block 0 holds the directory, one 128-byte frame
     * per block (0x51 = in use, first block of its file; the file name at +10);
     * block n's data is at n * 8192. */
    std::vector<unsigned char> mc(131072);
    FILE* f = plat::open_file(card_file(), "rb");
    if (!f) return out;
    const size_t got = std::fread(mc.data(), 1, mc.size(), f);
    std::fclose(f);
    if (got != mc.size() || mc[0] != 'M' || mc[1] != 'C') return out;
    if (card_ok) *card_ok = true;
    for (int i = 1; i < 16; ++i) {
        const unsigned char* fr = mc.data() + i * 128;
        if (fr[0] != 0x51 || std::memcmp(fr + 10, kPrefix, sizeof kPrefix - 1) != 0) continue;
        const unsigned char* b = mc.data() + i * 8192;
        if (!save_ok(b)) continue;   /* also leaves out the game's other files (emblems) */
        Save s;
        for (int k = 10; k < 30 && fr[k] >= 0x20 && fr[k] < 0x7F; ++k) s.file.push_back((char)fr[k]);
        s.ac = name(b + kAcName);
        s.pilot = name(b + kPilotName);
        s.credits = (unsigned)b[kCredits] | (unsigned)b[kCredits + 1] << 8 |
                    (unsigned)b[kCredits + 2] << 16 | (unsigned)b[kCredits + 3] << 24;
        out.push_back(std::move(s));
    }
    (void)kSaveBytes;
    std::sort(out.begin(), out.end(), [](const Save& a, const Save& b) { return a.file < b.file; });
    return out;
}

} /* namespace saves */
