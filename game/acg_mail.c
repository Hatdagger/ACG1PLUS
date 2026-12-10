/* Mail from other games in Phantasma's mail table (mail folders, first piece).
 *
 * Phantasma's mail block S = 0x8018D5D0 has 64 slots and the disc uses 0 .. 13 (scenario.md §5,
 * mail-earned-parts-pp.md §2). The plan puts Master of Arena's mail in slots 14 .. 33 and Armored Core 1's from 34,
 * so the game's own delivery and save keep working for all of them.
 *
 * Trap (scenario.md §5a): every time the Mail screen opens, the game reloads MIS.T 818 and its callback copies the
 * disc's 64 trigger pairs over S+0x40, so triggers written once (or kept in the save) are lost. This file writes
 * our triggers back just before the game decides what is due: on entry to the due-check (0x80093C04) and to the
 * delivery (0x80093D84). Both then run as usual.
 *
 * The triggers come from content/mail/mail.txt (made on the player's PC with the other content packs):
 *     acg1plus-mail 1
 *     <slot> <group> <kind> <value>        one line per mail; '#' starts a comment
 * slot 14 .. 63 (0 .. 13 are Phantasma's own and are never touched), group 1 = Master of Arena, 2 = Armored Core 1,
 * kind / value as the game's table (0 chapter, 1 mission completed, 2 mission played; 4 and up are never delivered
 * by the game, kept for our own deliveries later). No file = nothing changes.
 *
 * Not here yet: the mail texts (Phantasma's MIS.T text entries are full; the page loads need redirecting), the
 * source picker on the Mail screen, earned-part shop rules. Project Phantasma USA addresses; both hooks check
 * their code words first. Stands aside during netplay.
 */
#include "acg_mail.h"
#include "acg_mission_files.h"

#include "cpu_state.h"
#include "func_override.h"
#include "mod_netplay.h"
#include "mod_plugins.h"

#include <stdio.h>
#include <string.h>

#define MAIL_S          0x8018D5D0u   /* mail block */
#define MAIL_TRIGGERS   (MAIL_S + 0x40u)
#define G_DUE_CHECK     0x80093C04u   /* FDAT 201 +0x4AB34 */
#define G_DELIVER       0x80093D84u   /* FDAT 201 +0x4ACB4 */

static struct { uint8_t used, group, kind, value; } s_mail[ACG_MAIL_SLOTS];
static int s_loaded = -1;   /* -1 not read yet, else number of mails read */

static void load(void)
{
    if (s_loaded >= 0) return;
    s_loaded = 0;
    char path[1200];
    snprintf(path, sizeof path, "%smail/mail.txt", acg_content_dir());
    FILE* f = fopen(path, "r");
    if (!f) return;
    char line[256];
    if (!fgets(line, sizeof line, f) || strncmp(line, "acg1plus-mail 1", 15) != 0) {
        fprintf(stderr, "[acg mail] mail.txt is not format 1, ignored\n");
        fclose(f);
        return;
    }
    while (fgets(line, sizeof line, f)) {
        char* hash = strchr(line, '#');
        if (hash) *hash = 0;
        unsigned slot, group, kind, value;
        if (sscanf(line, "%u %u %u %u", &slot, &group, &kind, &value) != 4) continue;
        if (slot < ACG_MAIL_FIRST_FREE || slot >= ACG_MAIL_SLOTS || group == ACG_MAIL_PHANTASMA || group > 255
            || kind > 255 || value > 255) {
            fprintf(stderr, "[acg mail] line skipped: slot %u group %u kind %u value %u\n", slot, group, kind, value);
            continue;
        }
        s_mail[slot].used = 1;
        s_mail[slot].group = (uint8_t)group;
        s_mail[slot].kind = (uint8_t)kind;
        s_mail[slot].value = (uint8_t)value;
        s_loaded++;
    }
    fclose(f);
    fprintf(stderr, "[acg mail] %d mail triggers from mail.txt\n", s_loaded);
}

int acg_mail_group(unsigned slot)
{
    if (slot >= ACG_MAIL_SLOTS) return -1;
    if (slot < ACG_MAIL_FIRST_FREE) return ACG_MAIL_PHANTASMA;
    load();
    return s_mail[slot].used ? s_mail[slot].group : -1;
}

static int apply(struct CPUState* cpu)
{
    (void)cpu;
    if (psx_mod_netplay_is_active()) return 0;
    load();
    for (unsigned i = ACG_MAIL_FIRST_FREE; i < ACG_MAIL_SLOTS; i++) {
        if (!s_mail[i].used) continue;
        psx_mod_write_byte(MAIL_TRIGGERS + 2u * i, s_mail[i].kind);
        psx_mod_write_byte(MAIL_TRIGGERS + 2u * i + 1u, s_mail[i].value);
    }
    return 0;   /* the game's routine runs as usual, with our triggers in place */
}

PSX_MOD_CONSTRUCTOR(acg_mail_register)
{
    /* First instructions of each routine (lui / addiu of its table address), checked before every call. */
    static const uint32_t g_due[2] = { 0x3C028018u, 0x24446A40u };
    static const uint32_t g_deliver[2] = { 0x3C028019u, 0x2444D5D0u };
    if (func_override_add_guarded("acg:mail:due", G_DUE_CHECK, apply, g_due, 2, 0) != FO_OK)
        fprintf(stderr, "[acg mail] could not register the due-check hook\n");
    if (func_override_add_guarded("acg:mail:deliver", G_DELIVER, apply, g_deliver, 2, 0) != FO_OK)
        fprintf(stderr, "[acg mail] could not register the delivery hook\n");
}
