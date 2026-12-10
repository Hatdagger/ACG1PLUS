/* Extra fight stages: stage files the disc doesn't have, served from content/pp-stages/ (acg_stage_files.c). */
#pragma once

#ifdef __cplusplus
extern "C" {
#endif

struct CPUState;

/* Called from the file-load hook (acg_mission_files.c) before anything else: 1 = this load was served. */
int acg_stage_files_load(struct CPUState* cpu);

#ifdef __cplusplus
}
#endif
