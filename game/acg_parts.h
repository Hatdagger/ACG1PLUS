/* Master of Arena parts in Phantasma's shop, garage and fights, served from content/parts/ (acg_parts.c). */
#pragma once

#ifdef __cplusplus
extern "C" {
#endif

struct CPUState;

/* Called from the file-load hook (acg_mission_files.c) first: 1 = this load was handled. */
int acg_parts_load(struct CPUState* cpu);

#ifdef __cplusplus
}
#endif
