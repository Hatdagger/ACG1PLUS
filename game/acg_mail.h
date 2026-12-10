/* Mail from other games in Phantasma's mail table: see acg_mail.c. */
#pragma once

#ifdef __cplusplus
extern "C" {
#endif

#define ACG_MAIL_SLOTS      64u   /* Phantasma's mail table */
#define ACG_MAIL_FIRST_FREE 14u   /* 0 .. 13 are Phantasma's own mail */

enum AcgMailGroup { ACG_MAIL_PHANTASMA = 0, ACG_MAIL_MOA = 1, ACG_MAIL_AC1 = 2 };

/* Which game a mail slot belongs to (for the Mail screen's source picker, not built yet), or -1 for an unused
 * slot. Slots 0 .. 13 are Phantasma's; the others come from content/mail/mail.txt. */
int acg_mail_group(unsigned slot);

#ifdef __cplusplus
}
#endif
