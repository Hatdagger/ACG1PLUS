/* Master of Arena parts on Project Phantasma: shop, garage, fights and prizes.
 *
 * The pack (content/parts/, made on the player's PC from their own MoA disc by tools/parts/moa_parts_pack.py) holds
 * MoA parts whose number is free on Phantasma (the slot is DUMMY there), so each keeps MoA's number and the game's
 * shop, garage, save and prize code treat it like one of its own (content-data.md §1a, parts-pp.md). What this adds:
 *
 * 1. Tables. Right after the boot program loads the menu module (FDAT 201, loader call at 0x80012E24), each part's
 *    record goes into its DUMMY slot of the part table, AW-R/4's weapon detail into the weapon-arms detail table,
 *    and the part's new-game stock into the new-game stock table 0x800B42D4 (the game copies that table itself
 *    when a new game starts; mail's earned.txt still takes earned parts out afterwards). Old saves keep their shop.
 * 2. Body combinations (parts-pp.md §4). The fight-body lookup in the stat compile only knows Phantasma's arms and
 *    legs. MoA's lists differ only by these rules, applied in place (every list has room; checked against MoA's
 *    disc): arms lists with AN-101 get AN-891-S (8), weapon-arms lists get AW-R/4 (21); LN-S3 (9) leaves the medium
 *    legs for the heavy ones; reverse-joint lists get LB-H230 (20), four-legged LF-TR-0 (24), caterpillar
 *    LC-HTP-H5 (32). Core XXL-D0 (4) uses the XCA-00 bodies like MoA: during the compile 0x8009A238 the core-0 rows
 *    are relabelled 4 and put back right after, so the lookup finds them and the stats still read core 4.
 * 3. Files. Garage / shop models (MENU_TMD, archive 5), part textures (archives 7-18) and fight models (the PA body
 *    file registered as archive 0) are served from the pack by (archive, entry[, body set]):
 *      - synchronous reads 0x800171B4 (fight models; chained from acg_mission_files.c) and their size 0x80016974;
 *      - queued reads: 0x800168A0 looks up the entry (we give our size), 0x800167A0 queues the read into a buffer,
 *        and when the read is done 0x8001674C checks the buffer's checksum. For our buffers that check is where
 *        our bytes go in, then the game's callback gets them as if from the disc.
 *    The body set comes from the archive-0 name given to 0x80017244 ("P0\PA07.T").
 *
 * Project Phantasma USA addresses; every hook checks its routine's first words. No pack = nothing changes. Stands
 * aside during netplay (both sides would need the same pack). Nothing here is game data.
 */
#include "acg_parts.h"
#include "acg_mission_files.h"   /* acg_content_dir */

#include "cpu_state.h"
#include "func_override.h"
#include "mod_netplay.h"
#include "mod_plugins.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* ---- addresses ---------------------------------------------------------------------------------------------- */

#define G_LOADER        0x800171B4u   /* exe: loader(archive, entry, dest), synchronous */
#define G_SIZE          0x80016974u   /* exe: size(archive, entry) = sectors * 2048 */
#define G_LOOKUP        0x800168A0u   /* exe: lookup(archive, entry, info) -> size; before a queued read */
#define G_QUEUE         0x800167A0u   /* exe: queue(16, info, size, buffer, callback) */
#define G_CHECKSUM      0x8001674Cu   /* exe: checksum(buffer, sectors) -> 0 good */
#define G_REGISTER      0x80017244u   /* exe: register(archive, name) */
#define RA_MENU_LOAD    0x80012E2Cu   /* loader(2, 201, 0x800490D0) at 0x80012E24 */
#define MENU_LOAD_AT    0x800490D0u
#define MENU_ENTRY      201u

#define G_COMPILE       0x8009A238u   /* menu: stat compile(player) */
#define BUILD_CORE      0x800342B4u   /* the build being compiled: core byte */
#define COMBO_TABLE     0x800BC7B8u   /* 72 x 12: core, 3 pad, arms list ptr, legs list ptr */
#define COMBO_ROWS      72u
#define NEWGAME_STOCK   0x800B42D4u   /* 256 bytes, copied to the stock table on a new game */
#define WARMS_DETAIL    0x800B9BDCu   /* weapon-arms detail, 24 bytes per arms id - 12 */

typedef struct { const char* name; uint32_t table, stride, count; } Kind;
static const Kind s_kinds[] = {       /* content-data.md §1, PP FDAT 201 */
    { "head", 0x800B64FCu, 60, 18 }, { "core", 0x800B6934u, 56, 11 }, { "legs", 0x800B6B9Cu, 72, 40 },
    { "arms", 0x800B76DCu, 52, 24 }, { "blade", 0x800B8B54u, 52, 9 }, { "booster", 0x800B8D28u, 48, 14 },
    { "fcs", 0x800B8FC8u, 96, 16 }, { "gen", 0x800B95C8u, 48, 15 }, { "back", 0x800B7F58u, 52, 59 },
};
#define BACK_DETAIL     0x800B9F54u   /* back-weapon detail, 24 bytes per back id */

/* where each kind sits in the build (0x800342B4); back weapons have two places (left, right) */
static int build_offsets(const char* kind, uint32_t out[2])
{
    static const struct { const char* k; int a, b; } t[] = {
        { "core", 0, -1 }, { "booster", 1, -1 }, { "head", 2, -1 }, { "arms", 3, -1 }, { "blade", 4, -1 },
        { "back", 6, 7 }, { "gen", 8, -1 }, { "fcs", 9, -1 }, { "legs", 0xB, -1 },
    };
    for (size_t i = 0; i < sizeof t / sizeof t[0]; i++)
        if (strcmp(kind, t[i].k) == 0) { out[0] = (uint32_t)t[i].a; out[1] = (uint32_t)t[i].b; return t[i].b >= 0 ? 2 : 1; }
    return 0;
}

/* ---- the pack ----------------------------------------------------------------------------------------------- */

#define MAX_PARTS 64
#define MAX_FILES 1024

typedef struct { int kind; unsigned id, index, stock; int spec; uint8_t rec[96]; int has_detail; uint8_t detail[24]; } Part;
typedef struct { uint16_t arc, entry; int16_t set; uint32_t size; char name[40]; } File;

static Part s_parts[MAX_PARTS];
static int s_nparts;
static File s_files[MAX_FILES];
static int s_nfiles;
static int s_loaded;                  /* 0 not read, 1 read */
static int s_has_core4, s_has[2][64]; /* [0] arms ids, [1] legs ids in the pack (MoA-only parts) */
static int s_nspec;                   /* "MoA" copies of changed Phantasma parts */

static void note(const char* what) { fprintf(stderr, "[acg parts] %s\n", what); }

static FILE* open_pack(const char* name, const char* mode)
{
    char p[1200];
    if (strstr(name, "..") || strchr(name, '\\') || name[0] == '/') return NULL;
    snprintf(p, sizeof p, "%sparts/%s", acg_content_dir(), name);
    return fopen(p, mode);
}

static long read_small(const char* name, uint8_t* out, size_t want)
{
    FILE* f = open_pack(name, "rb");
    if (!f) return -1;
    size_t n = fread(out, 1, want, f);
    fclose(f);
    return (long)n;
}

static int kind_of(const char* s)
{
    for (int i = 0; i < (int)(sizeof s_kinds / sizeof s_kinds[0]); i++)
        if (strcmp(s, s_kinds[i].name) == 0) return i;
    return -1;
}

static void load(void)
{
    if (s_loaded) return;
    s_loaded = 1;
    FILE* f = open_pack("parts.txt", "r");
    if (!f) return;
    char line[512];
    if (!fgets(line, sizeof line, f) || strncmp(line, "acg1plus-parts 1", 16) != 0) {
        note("parts.txt is not format 1, ignored");
        fclose(f);
        return;
    }
    while (fgets(line, sizeof line, f)) {
        char* hash = strchr(line, '#');
        if (hash) *hash = 0;
        char what[16], a[24];
        unsigned x, y, z;
        int used = 0;
        if (sscanf(line, "%15s", what) != 1) continue;
        if (strcmp(what, "part") == 0 && s_nparts < MAX_PARTS
            && sscanf(line, "part %23s %u %u %u%n", a, &x, &y, &z, &used) == 4) {
            Part p;
            memset(&p, 0, sizeof p);
            p.kind = kind_of(a);
            p.id = x; p.index = y; p.stock = z; p.spec = -1;
            if (p.kind < 0 || p.id >= s_kinds[p.kind].count || p.index == 0 || p.index > 255 || p.stock > 2) {
                fprintf(stderr, "[acg parts] part line skipped: %s %u\n", a, x);
                continue;
            }
            int ok = 0;
            for (char* tok = strtok(line + used, " \t\r\n"); tok; tok = strtok(NULL, " \t\r\n")) {
                if (strncmp(tok, "rec=", 4) == 0)
                    ok = read_small(tok + 4, p.rec, s_kinds[p.kind].stride) == (long)s_kinds[p.kind].stride;
                else if (strncmp(tok, "detail=", 7) == 0)
                    p.has_detail = read_small(tok + 7, p.detail, 24) == 24;
                else if (strncmp(tok, "spec=", 5) == 0) {
                    const long o = strtol(tok + 5, NULL, 10);
                    if (o >= 0 && (unsigned long)o < s_kinds[p.kind].count && (unsigned long)o != p.id) p.spec = (int)o;
                }
            }
            if (!ok) {
                fprintf(stderr, "[acg parts] %s %u: record missing or the wrong size\n", a, x);
                continue;
            }
            if (p.spec < 0 && p.kind == kind_of("core") && p.id == 4) s_has_core4 = 1;
            if (p.spec < 0 && p.kind == kind_of("arms")) s_has[0][p.id] = 1;
            if (p.spec < 0 && p.kind == kind_of("legs")) s_has[1][p.id] = 1;
            if (p.spec >= 0) s_nspec++;
            s_parts[s_nparts++] = p;
        } else if (strcmp(what, "file") == 0 && s_nfiles < MAX_FILES) {
            char name[64];
            int set = -1;
            if (sscanf(line, "file %u %u %63s set=%d", &x, &y, name, &set) < 3) continue;
            if (x > 31 || y > 0xFFFF || set > 71 || strlen(name) >= sizeof s_files[0].name) continue;
            FILE* g = open_pack(name, "rb");
            if (!g) { fprintf(stderr, "[acg parts] %s missing\n", name); continue; }
            fseek(g, 0, SEEK_END);
            long n = ftell(g);
            fclose(g);
            if (n <= 0 || n > 0x40000 || (n & 0x7FF)) { fprintf(stderr, "[acg parts] %s: odd size\n", name); continue; }
            File* e = &s_files[s_nfiles++];
            e->arc = (uint16_t)x; e->entry = (uint16_t)y; e->set = (int16_t)set; e->size = (uint32_t)n;
            snprintf(e->name, sizeof e->name, "%s", name);
        }
    }
    fclose(f);
    fprintf(stderr, "[acg parts] pack: %d parts, %d files\n", s_nparts, s_nfiles);
}

static int active(void)
{
    if (psx_mod_netplay_is_active()) return 0;
    load();
    return s_nparts > 0;
}

/* ---- 3. files ------------------------------------------------------------------------------------------------ */

static int s_pa_set = -1;             /* body set registered as archive 0 */

static const File* find_file(uint32_t arc, uint32_t entry)
{
    for (int i = 0; i < s_nfiles; i++) {
        const File* e = &s_files[i];
        if (e->arc != arc || e->entry != entry) continue;
        if (arc == 0 && e->set != s_pa_set) continue;
        return e;
    }
    return NULL;
}

static int copy_in(const File* e, uint32_t at)
{
    FILE* f = open_pack(e->name, "rb");
    if (!f) return 0;
    uint8_t buf[2048];
    uint32_t left = e->size;
    while (left) {
        size_t k = fread(buf, 1, sizeof buf, f);
        if (k == 0) break;
        size_t i = 0;
        if ((at & 3u) == 0)
            for (; i + 4 <= k; i += 4)
                psx_mod_write_word(at + (uint32_t)i, (uint32_t)buf[i] | (uint32_t)buf[i + 1] << 8
                                   | (uint32_t)buf[i + 2] << 16 | (uint32_t)buf[i + 3] << 24);
        for (; i < k; i++) psx_mod_write_byte(at + (uint32_t)i, buf[i]);
        at += (uint32_t)k; left -= (uint32_t)k;
    }
    fclose(f);
    return left == 0;
}

static int register_archive(struct CPUState* cpu)
{
    if ((cpu->gpr[4] & 0xFFFFu) != 0) return 0;
    char s[24];
    uint32_t p = cpu->gpr[5];
    int n = 0;
    for (; n < (int)sizeof s - 1; n++) {
        s[n] = (char)psx_mod_read_byte(p + (uint32_t)n);
        if (!s[n]) break;
    }
    s[n] = 0;
    const char* pa = strstr(s, "PA");
    s_pa_set = (pa && pa[2] >= '0' && pa[2] <= '9' && pa[3] >= '0' && pa[3] <= '9') ? (pa[2] - '0') * 10 + (pa[3] - '0') : -1;
    if (getenv("ACG1PLUS_PARTS_LOG")) fprintf(stderr, "[acg parts] body set %d (%s)\n", s_pa_set, s);
    return 0;
}

static int size_query(struct CPUState* cpu)
{
    if (!active()) return 0;
    const File* e = find_file(cpu->gpr[4] & 0xFFFFu, cpu->gpr[5] & 0xFFFFu);
    if (!e) return 0;
    cpu->gpr[2] = e->size;
    return 1;
}

/* Queued reads: the lookup says the next queued read is ours; the queue call names its buffer; the checksum
 * after the read is where our bytes go in. */
#define MAX_PENDING 32
static const File* s_next;
static struct { uint32_t buf; const File* f; } s_pending[MAX_PENDING];

static int lookup(struct CPUState* cpu)
{
    s_next = NULL;
    if (cpu->gpr[6] == 0 || !active()) return 0;
    const File* e = find_file(cpu->gpr[4] & 0xFFFFu, cpu->gpr[5] & 0xFFFFu);
    if (!e) return 0;
    func_override_call_original(cpu);   /* fills the read position from the disc's entry */
    cpu->gpr[2] = e->size;              /* the read covers our bytes (the sectors that follow are read and replaced) */
    s_next = e;
    return 1;
}

static int queue_read(struct CPUState* cpu)
{
    const File* e = s_next;
    s_next = NULL;
    if (!e || cpu->gpr[4] != 16u) return 0;
    const uint32_t buf = cpu->gpr[7];
    int slot = -1;
    for (int i = 0; i < MAX_PENDING; i++) {
        if (s_pending[i].f && s_pending[i].buf == buf) { slot = i; break; }
        if (!s_pending[i].f && slot < 0) slot = i;
    }
    if (slot < 0) { note("too many queued reads, one left to the disc"); return 0; }
    s_pending[slot].buf = buf;
    s_pending[slot].f = e;
    return 0;                           /* the game queues the read as usual */
}

static int checksum(struct CPUState* cpu)
{
    const uint32_t buf = cpu->gpr[4];
    for (int i = 0; i < MAX_PENDING; i++) {
        if (!s_pending[i].f || s_pending[i].buf != buf) continue;
        const File* e = s_pending[i].f;
        s_pending[i].f = NULL;
        if (!copy_in(e, buf)) { fprintf(stderr, "[acg parts] %s: short read\n", e->name); return 0; }
        if (getenv("ACG1PLUS_PARTS_LOG")) fprintf(stderr, "[acg parts] served %s (queued)\n", e->name);
        cpu->gpr[2] = 0;                /* good */
        return 1;
    }
    return 0;
}

/* ---- 1. tables ---------------------------------------------------------------------------------------------- */

static int read_list(uint32_t at, uint8_t* ids, int* cap)
{
    int n = 0;
    while (n < 32 && psx_mod_read_byte(at + (uint32_t)n) != 0xFF) { ids[n] = (uint8_t)psx_mod_read_byte(at + (uint32_t)n); n++; }
    if (n >= 32) return -1;
    int c = n + 1;
    while ((at + (uint32_t)c) & 3u) c++;
    *cap = c;
    return n;
}

static int has(const uint8_t* ids, int n, int v)
{
    for (int i = 0; i < n; i++) if (ids[i] == v) return 1;
    return 0;
}

static void fix_list(uint32_t at, int legs, int* changed, int* full)
{
    uint8_t ids[40];
    int cap, n = read_list(at, ids, &cap);
    if (n < 0) return;
    const int old = n;
    uint8_t want[40];
    int m = 0;
    for (int i = 0; i < n; i++) {
        if (legs && ids[i] == 9 && s_has[1][9] && has(ids, n, 0) && has(ids, n, 3)) continue;   /* LN-S3 is heavy */
        want[m++] = ids[i];
    }
    static const struct { int legs, key, add; } rules[] = {
        { 0, 0, 8 }, { 0, 12, 21 }, { 1, 2, 9 }, { 1, 14, 20 }, { 1, 21, 24 }, { 1, 27, 32 },
    };
    for (size_t r = 0; r < sizeof rules / sizeof rules[0]; r++)
        if (rules[r].legs == legs && s_has[legs][rules[r].add] && has(ids, n, rules[r].key) && !has(want, m, rules[r].add))
            want[m++] = (uint8_t)rules[r].add;
    if (m == old && memcmp(want, ids, (size_t)m) == 0) return;
    if (m + 1 > cap) { (*full)++; return; }
    for (int i = 0; i < m; i++) psx_mod_write_byte(at + (uint32_t)i, want[i]);
    for (int i = m; i < cap; i++) psx_mod_write_byte(at + (uint32_t)i, i == m ? 0xFF : 0);
    (*changed)++;
}

static int is_dummy(uint32_t rec)
{
    static const char d[] = "DUMMY";
    for (uint32_t i = 0; i < 5; i++) if (psx_mod_read_byte(rec + i) != (uint8_t)d[i]) return 0;
    return 1;
}

static void patch_menu(void)
{
    /* is it Phantasma's menu module? (the compile's first words and the combination table's first row) */
    if (psx_mod_read_word(G_COMPILE) != 0x27BDFFB8u || psx_mod_read_word(G_COMPILE + 4u) != 0xAFB60040u) return;
    int put = 0;
    for (int i = 0; i < s_nparts; i++) {
        const Part* p = &s_parts[i];
        const Kind* k = &s_kinds[p->kind];
        const uint32_t rec = k->table + k->stride * p->id;
        /* only a DUMMY slot, or one we filled before (same name): never over a real Phantasma part */
        int ours = 1;
        for (uint32_t b = 0; b < 18; b++) if (psx_mod_read_byte(rec + b) != p->rec[b]) { ours = 0; break; }
        if (!is_dummy(rec) && !ours) {
            fprintf(stderr, "[acg parts] %s %u: Phantasma has a part there, left alone\n", k->name, p->id);
            continue;
        }
        for (uint32_t b = 0; b < k->stride; b++) psx_mod_write_byte(rec + b, p->rec[b]);
        if (p->has_detail && strcmp(k->name, "arms") == 0 && p->id >= 12 && p->id < 28)
            for (uint32_t b = 0; b < 24; b++) psx_mod_write_byte(WARMS_DETAIL + 24u * (p->id - 12u) + b, p->detail[b]);
        if (p->has_detail && strcmp(k->name, "back") == 0)
            for (uint32_t b = 0; b < 24; b++) psx_mod_write_byte(BACK_DETAIL + 24u * p->id + b, p->detail[b]);
        psx_mod_write_byte(NEWGAME_STOCK + p->index, (uint8_t)p->stock);
        put++;
    }
    int changed = 0, full = 0;
    for (uint32_t r = 0; r < COMBO_ROWS; r++) {
        const uint32_t row = COMBO_TABLE + 12u * r;
        const uint32_t arms = psx_mod_read_word(row + 4u), legs = psx_mod_read_word(row + 8u);
        if ((arms >> 24) != 0x80u || (legs >> 24) != 0x80u) { note("combination table not as mapped, left alone"); break; }
        fix_list(arms, 0, &changed, &full);
        fix_list(legs, 1, &changed, &full);
    }
    fprintf(stderr, "[acg parts] menu: %d parts in, %d body lists updated%s\n", put, changed, full ? " (some lists full!)" : "");
}

/* ---- 2. the stat compile: core XXL-D0 and the "MoA" copies ------------------------------------------------- */

/* A "MoA" copy (spec=N) fights as the Phantasma part it copies: for the compile, the original's record (and back
 * weapon detail) is swapped for the copy's and the build names the original, so the body lookup, the fight models
 * and every id the fight sees are the original's, with MoA's numbers. All put back right after. */
#define MAX_SWAPS 12
static int compile(struct CPUState* cpu)
{
    if (!active()) return 0;
    const int core4 = s_has_core4 && psx_mod_read_byte(BUILD_CORE) == 4u;
    struct { uint32_t at, n; uint8_t old[96]; } saved[MAX_SWAPS];
    struct { uint32_t at; uint8_t v; } bytes[MAX_SWAPS];
    int ns = 0, nb = 0;
    for (int i = 0; i < s_nparts && s_nspec; i++) {
        const Part* p = &s_parts[i];
        if (p->spec < 0) continue;
        const Kind* k = &s_kinds[p->kind];
        uint32_t off[2];
        const int n = build_offsets(k->name, off);
        int used = 0;
        for (int s = 0; s < n; s++)
            if (psx_mod_read_byte(BUILD_CORE + off[s]) == p->id && nb < MAX_SWAPS) {
                bytes[nb].at = BUILD_CORE + off[s]; bytes[nb].v = (uint8_t)p->id; nb++;
                psx_mod_write_byte(BUILD_CORE + off[s], (uint8_t)p->spec);
                used = 1;
            }
        if (!used || ns + 2 > MAX_SWAPS) continue;
        const uint32_t rec = k->table + k->stride * (uint32_t)p->spec;
        saved[ns].at = rec; saved[ns].n = k->stride;
        for (uint32_t b = 0; b < k->stride; b++) { saved[ns].old[b] = psx_mod_read_byte(rec + b); psx_mod_write_byte(rec + b, p->rec[b]); }
        ns++;
        if (p->has_detail && strcmp(k->name, "back") == 0) {
            const uint32_t det = BACK_DETAIL + 24u * (uint32_t)p->spec;
            saved[ns].at = det; saved[ns].n = 24;
            for (uint32_t b = 0; b < 24; b++) { saved[ns].old[b] = psx_mod_read_byte(det + b); psx_mod_write_byte(det + b, p->detail[b]); }
            ns++;
        }
    }
    if (!core4 && !nb) return 0;
    uint8_t moved[COMBO_ROWS];
    for (uint32_t r = 0; r < COMBO_ROWS; r++) {
        moved[r] = core4 && psx_mod_read_byte(COMBO_TABLE + 12u * r) == 0;
        if (moved[r]) psx_mod_write_byte(COMBO_TABLE + 12u * r, 4);
    }
    func_override_call_original(cpu);
    for (uint32_t r = 0; r < COMBO_ROWS; r++)
        if (moved[r]) psx_mod_write_byte(COMBO_TABLE + 12u * r, 0);
    for (int i = ns - 1; i >= 0; i--)
        for (uint32_t b = 0; b < saved[i].n; b++) psx_mod_write_byte(saved[i].at + b, saved[i].old[b]);
    for (int i = 0; i < nb; i++) psx_mod_write_byte(bytes[i].at, bytes[i].v);
    return 1;
}

/* ---- the synchronous loader (chained from acg_mission_files.c) ---------------------------------------------- */

int acg_parts_load(struct CPUState* cpu)
{
    const uint32_t arc = cpu->gpr[4] & 0xFFFFu, entry = cpu->gpr[5] & 0xFFFFu, dest = cpu->gpr[6];
    if (cpu->gpr[31] == RA_MENU_LOAD && arc == 2u && entry == MENU_ENTRY && dest == MENU_LOAD_AT) {
        if (!active()) return 0;
        func_override_call_original(cpu);
        const uint32_t v0 = cpu->gpr[2];
        patch_menu();
        cpu->gpr[2] = v0;
        return 1;
    }
    if (!active()) return 0;
    const File* e = find_file(arc, entry);
    if (!e) return 0;
    if (!copy_in(e, dest)) return 0;
    if (getenv("ACG1PLUS_PARTS_LOG")) fprintf(stderr, "[acg parts] served %s\n", e->name);
    cpu->gpr[2] = 0;                  /* the loader returns 0 once the read is good */
    return 1;
}

PSX_MOD_CONSTRUCTOR(acg_parts_register)
{
    static const uint32_t g_size[2] = { 0x3084FFFFu, 0x00041840u };
    static const uint32_t g_lookup[2] = { 0x27BDFFE0u, 0x3084FFFFu };
    static const uint32_t g_queue[2] = { 0x27BDFFD0u, 0xAFB20018u };
    static const uint32_t g_sum[2] = { 0x3C071234u, 0x34E75678u };
    static const uint32_t g_reg[2] = { 0x27BDF740u, 0x3C028004u };
    static const uint32_t g_compile[2] = { 0x27BDFFB8u, 0xAFB60040u };
    /* Credits: the size, lookup and checksum stand in for table reads (free, like fast loading); the others let
     * the game's own routine run (wraps time themselves). */
    static const struct { const char* id; uint32_t at; FuncOverrideFn fn; const uint32_t* g; int32_t credit; } hooks[] = {
        { "acg:parts:size", G_SIZE, size_query, g_size, 0 },
        { "acg:parts:lookup", G_LOOKUP, lookup, g_lookup, FO_CREDIT_SELF },
        { "acg:parts:queue", G_QUEUE, queue_read, g_queue, 0 },
        { "acg:parts:checksum", G_CHECKSUM, checksum, g_sum, 0 },
        { "acg:parts:register", G_REGISTER, register_archive, g_reg, 0 },
        { "acg:parts:compile", G_COMPILE, compile, g_compile, FO_CREDIT_SELF },
    };
    for (size_t i = 0; i < sizeof hooks / sizeof hooks[0]; i++)
        if (func_override_add_guarded(hooks[i].id, hooks[i].at, hooks[i].fn, hooks[i].g, 2, hooks[i].credit) != FO_OK)
            fprintf(stderr, "[acg parts] could not register %s\n", hooks[i].id);
}
