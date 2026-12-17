#!/usr/bin/env python3
"""Check the MoA mission specs (docs/research/missions/moa/specs/*.json) against the data half made on the
player's PC by moa_mission_data.py: every placement, point, section, cutscene and radio line a spec names must
exist in that mission's data, every object type placed must have a unit entry, and only known condition /
action keys may be used (mission-spec.md §2.3 / §2.4). Since chat 4i also: a "steer", "rides_lift" or "broken"
gimmick key, a unit's "wreck", an effect's "types" and "pieces" and a cutscene's "radio" / "sections" must name
things the map has.

  python3 -I tools/mapping/missions/moa_spec_check.py --data OUT [--specs docs/research/missions/moa/specs]

Prints problems only (no game data); exit code 1 if any.
"""
import argparse, glob, json, os, sys

CONDS = {'ticks_after_load', 'after_event', 'ticks_after_control', 'ticks_after', 'destroyed', 'all_destroyed',
         'left_below', 'ap_zero', 'section_state', 'section_gone', 'point_gone', 'point_used', 'player_in_box', 'player_in_section',
         'player_below_y', 'player_on_floor', 'hook_event', 'timer_left_le', 'radio_idle', 'radio_showing', 'flag',
         'every', 'idle_ticks', 'all_destroyed_except', 'placement_below_y', 'damaged', 'all', 'any', 'not', 'note'}
ACTS = {'message', 'box', 'spawn', 'cutscene', 'flags', 'hook', 'code', 'end', 'set_flag', 'clear_flag', 'start_timer',
        'stop_timer', 'music', 'sound', 'unlock', 'lock', 'section_command', 'respawn_off', 'remove_point', 'give_part',
        'raven_beaten', 'hold_controls', 'fade', 'keep_alive', 'freeze', 'unfreeze', 'fall', 'streaks', 'break_sections', 'note'}

def walk_cond(c, out):
    if isinstance(c, list):
        for x in c: walk_cond(x, out)
        return
    if not isinstance(c, dict): return
    for k, v in c.items():
        out.append((k, v))
        if k in ('all', 'any', 'not'): walk_cond(v, out)

def main():
    ap = argparse.ArgumentParser()
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    ap.add_argument('--data', required=True)
    ap.add_argument('--specs', default=os.path.join(root, 'docs/research/missions/moa/specs'))
    a = ap.parse_args()
    msgs = json.load(open(os.path.join(a.data, 'moa-messages.json')))['com0']
    bad = 0
    for p in sorted(glob.glob(os.path.join(a.specs, 'moa-m*.json'))):
        s = json.load(open(p)); m = s['slot']
        d = json.load(open(os.path.join(a.data, s['data'])))['map']
        plc = {x['n']: x for x in d['placements']}
        pts = {x['n'] for x in d['points']}
        ptd = {x['n']: x for x in d['points']}
        sec = {x['n']: x for x in d['sections_with_handlers']}
        ncs = len(d['cutscenes'])
        probs = []
        def P(n, where):
            if n not in plc: probs.append('%s: placement %d not in the map' % (where, n))
        types = {x['type'] for x in plc.values() if x['n'] >= 4}
        have = {u['type'] for u in s.get('units', [])}
        for t in sorted(types - have): probs.append('units: placed type %d has no entry' % t)
        for t in sorted(have - types): probs.append('units: type %d is not placed (4-63)' % t)
        for g in s.get('gimmicks', []):
            for n in ([g['section']] if 'section' in g else g.get('sections', [])):
                if n not in sec: probs.append('gimmicks: section %d has no handler' % n)
            # Keys chat 4h / 4i added (mission-spec.md 2.2): what they name must exist.
            if g.get('broken', 'stays') != 'stays': probs.append('gimmicks: "broken" can only be "stays"')
            st = g.get('steer')
            if st is not None:
                if g.get('kind') != 'ship' or not g.get('sections'): probs.append('gimmicks: "steer" needs a ship gimmick with "sections"')
                if st.get('toward_section') not in sec: probs.append('gimmicks: steer toward_section %r has no handler' % st.get('toward_section'))
                for k in ('top_speed', 'after_ticks', 'push', 'jitter'):
                    if not isinstance(st.get('then', {}).get(k), int): probs.append('gimmicks: steer then.%s missing' % k)
        lift = s.get('player', {}).get('start', {}).get('rides_lift')
        if lift is not None and lift not in sec: probs.append('player start: rides_lift %r has no handler' % lift)
        for u in s.get('units', []):
            if u.get('wreck', 'placement') != 'placement': probs.append('units: type %d "wreck" can only be "placement"' % u['type'])
            if 'wreck' in u:
                # The wreck's placement number is the placement's disc word +0x20 (object +0x106), 255 = none.
                for x in plc.values():
                    if x['n'] >= 4 and x['type'] == u['type']:
                        w = int(x['extra'][4:8], 16); w = (w >> 8) | ((w & 255) << 8)
                        if w != 255 and w not in plc: probs.append('units: placement %d names wreck placement %d, not in the map' % (x['n'], w))
        for fx in s.get('effects', []):
            for t in fx.get('types', []):
                if t not in have: probs.append('effects: %s type %d has no unit entry' % (fx.get('kind'), t))
            # hull_smoke's "pieces" (m1; the numbers Armored-CoreR draws the effect from): sections and points must exist.
            for pc in fx.get('pieces', []):
                if pc.get('section') not in sec: probs.append('effects: %s piece section %r has no handler' % (fx.get('kind'), pc.get('section')))
                for n in pc.get('points', []):
                    if n not in pts: probs.append('effects: %s piece point %d unused in the map' % (fx.get('kind'), n))
        for c in s.get('cutscenes', []):
            if c.get('n', 0) >= ncs: probs.append('cutscenes: %r missing in the map' % c.get('n')); continue
            ticks = d['cutscenes'][c['n']]['ticks']
            for r in c.get('radio', []):
                if not (0 <= r['line'] < len(msgs) and msgs[r['line']]): probs.append('cutscene %d: radio line %d empty' % (c['n'], r['line']))
                if not 0 <= r['tick'] <= ticks: probs.append('cutscene %d: radio tick %d past its %d ticks' % (c['n'], r['tick'], ticks))
            for r in c.get('sections', []):
                if r['section'] not in sec: probs.append('cutscene %d: section %d has no handler' % (c['n'], r['section']))
                if not 0 <= r['tick'] <= ticks: probs.append('cutscene %d: section tick %d past its %d ticks' % (c['n'], r['tick'], ticks))
        point_dos = []
        for q in s.get('points', []):
            for n in ([q['point']] if 'point' in q else q.get('points', [])):
                if n not in pts: probs.append('points: point %d unused in the map' % n)
            if q.get('role') == 'pickup' and q.get('point') in ptd:
                # A pickup's "do" must say what the point's stored event does (mission-spec.md 2.2, 3.7).
                x = ptd[q['point']]; e = x['event1']; want = None
                if e['kind'] == 7: want = [{'message': e['a']}, {'give_part': e['b']}]
                elif e['kind'] in (5, 6):
                    want = [{'message': e['a']}] + ([{'give_part': e['b']}] if e['b'] else [])
                    want.append({'end': 'complete', 'code': '0x80'} if e['kind'] == 5 else {'end': 'failed', 'code': '0x100'})
                if 'do' not in q: probs.append('points: pickup %d has no "do"' % q['point'])
                elif want is not None and q['do'] != want: probs.append('points: pickup %d "do" differs from the point event (kind %d)' % (q['point'], e['kind']))
                if bool(q.get('once', True)) != bool(x['next_or_once']): probs.append('points: pickup %d "once" differs from the point byte' % q['point'])
                if x['class'] not in (0x33, 0x35, 0x36, 0x37): probs.append('points: pickup %d is class 0x%X, not a pickup class' % (q['point'], x['class']))
                point_dos.append(('point %d' % q['point'], q.get('do', [])))
        for r in s.get('raven', []): P(r['placement'], 'raven')
        conds = []
        for o in s.get('objectives', []): walk_cond(o.get('done_when'), conds)
        for o in s.get('fail', []): walk_cond(o.get('fail_when'), conds)
        ids = {e['id'] for e in s.get('events', [])}
        for e in s.get('events', []): walk_cond(e.get('when'), conds)
        for eid, acts in [(e['id'], e.get('do', [])) for e in s.get('events', [])] + point_dos:
            for act in acts:
                for k, v in act.items():
                    if k not in ACTS: probs.append('event %s: unknown action %s' % (eid, k))
                    if k == 'message' and not (0 <= v < len(msgs) and msgs[v]): probs.append('event %s: radio line %d empty' % (eid, v))
                    if k == 'spawn':
                        for n in v: P(n, 'event %s spawn' % eid)
                    if k == 'cutscene' and v >= ncs: probs.append('event %s: cutscene %d missing' % (eid, v))
                    if k in ('respawn_off', 'keep_alive'):
                        for n in (v if isinstance(v, list) else [v]): P(n, 'event %s' % eid)
        for k, v in conds:
            if k not in CONDS: probs.append('unknown condition %s' % k)
            elif k in ('destroyed',):
                for n in v: P(n, 'condition destroyed')
            elif k == 'ap_zero': P(v, 'condition ap_zero')
            elif k == 'damaged': P(v, 'condition damaged')
            elif k in ('section_gone',) and v not in sec and v not in range(512): probs.append('section %d' % v)
            elif k == 'section_state' and v['section'] not in sec: probs.append('section_state: %d has no handler' % v['section'])
            elif k in ('point_gone', 'point_used') and v not in pts: probs.append('%s: %d unused' % (k, v))
            elif k == 'player_in_box' and v['point'] not in pts: probs.append('player_in_box: point %d unused' % v['point'])
            elif k == 'after_event' and v not in ids: probs.append('after_event: no event %s' % v)
            elif k == 'radio_showing' and not msgs[v]: probs.append('radio_showing: line %d empty' % v)
        print('m%02d %-22s %-7s %s' % (m, s['name'], s.get('detail'), 'ok' if not probs else '%d problems' % len(probs)))
        for x in probs: print('    ' + x)
        bad += len(probs)
    sys.exit(1 if bad else 0)

if __name__ == '__main__':
    main()
