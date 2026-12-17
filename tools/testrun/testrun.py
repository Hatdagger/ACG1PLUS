#!/usr/bin/env python3
"""One-go test run: build the headless game, make the content packs, play every imported mission and stage.

    python3 -I tools/testrun/testrun.py all     --work W --game-dir G --out REPORT
    python3 -I tools/testrun/testrun.py sandbox --work W --game-dir G [--libwebp DIR]
    python3 -I tools/testrun/testrun.py content --work W --content C
    python3 -I tools/testrun/testrun.py run     --game-dir G --content C --out REPORT [--only ac1:1,3 moa:15 stage:42]

W is a folder holding the unpacked work packs (pp-disc/, and ac1-disc/ / ma-disc/ for those imports), each set up
with its own tools/setup.py. G is a throwaway game folder (RecompData/... is made inside it). Nothing is written
into this repository: the packs, the game and the report all go where the arguments point. See docs/testrun.md.

  sandbox  copies this repository (with its submodules) into G/RecompData/build/source, rebuilds a test disc image
           from the pp-disc packs (tools/build/packs_to_test_image.py), puts that image's md5 into the COPY's
           game.toml / aot/overlays.json, fetches libwebp with git if needed, and runs scripts/linux/build.sh.
  content  runs the importers into C: AC1 missions (tools/ac1import), MoA missions (tools/moaimport), PP stages
           30-39 for versus (tools/stageimport/arena_to_vs.py) and the MoA stage pack (moa_stage_pack.py).
  run      plays each item in its own fresh game process, one test switch at a time:
             AC1 slot / MoA mission: New Game -> hub -> MISSION -> first mission -> briefing (the test switch turns
             it into the imported mission), then the AC walks and fires for a while;
             stage n: the versus menu -> VS START (the versus test switch puts the match on stage n).
           Each item gets screenshots, its own game log and a verdict; report.md, report.json and index.html
           (a picture sheet) go in REPORT. --baseline OLD/report.json marks what changed since an earlier run.
  all      sandbox + content + run.

Only standard-library Python. Linux only (the sandbox route; the Windows game can't be driven from here).
"""
import argparse
import hashlib
import html
import json
import os
import re
import shutil
import signal
import socket
import struct
import subprocess
import sys
import time
import zlib

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EXE_NAME = 'ACG1PLUS_Game'
REAL_MD5 = '91badb09339ee7e3b6d235609e8da1be'   # the owner's disc, as in game.toml / aot/overlays.json

# Pad bits. The debug server takes an active-low word: 0xFFFF = nothing held.
PAD = {'select': 0x0001, 'start': 0x0008, 'up': 0x0010, 'right': 0x0020, 'down': 0x0040, 'left': 0x0080,
       'l2': 0x0100, 'r2': 0x0200, 'l1': 0x0400, 'r1': 0x0800,
       'triangle': 0x1000, 'circle': 0x2000, 'cross': 0x4000, 'square': 0x8000}
VS_STAGE_BYTE = 0x8008F5B0      # versus engine's stage byte (game/acg_stage_files.c)
END_CODE = 0x8003BF28           # mission_results +8 (ram-map.toml): 0 while a mission runs, set when it ends
PICKED_PP_STAGES = [25, 26, 27, 28, 29, 31, 32, 34, 35]   # owner's picks (stages-picked.md); 30-39 need built files
SWITCH_FILES = {'ac1': 'test-slot.txt', 'moa': 'test-mission.txt', 'pp-stages': 'vs-test-stage.txt'}


def say(*a):
    print(*a, flush=True)


# ---- debug server client ------------------------------------------------------------------------------------
class Debug:
    """One TCP connection per command (the game's server is happiest that way)."""

    def __init__(self, port):
        self.port = port

    def cmd(self, obj, timeout=20):
        s = socket.create_connection(('127.0.0.1', self.port), timeout=timeout)
        try:
            s.sendall((json.dumps(obj) + '\n').encode())
            buf = b''
            while not buf.endswith(b'\n'):
                c = s.recv(1 << 16)
                if not c:
                    break
                buf += c
        finally:
            s.close()
        try:
            return json.loads(buf.decode('utf-8', 'replace') or '{}')
        except ValueError:
            return {'ok': False, 'err': 'bad reply'}

    def try_cmd(self, obj, timeout=20):
        try:
            return self.cmd(obj, timeout)
        except OSError as e:
            return {'ok': False, 'err': str(e)}

    def frame(self):
        r = self.try_cmd({'cmd': 'frame'}, 10)
        return r.get('frame') if r.get('ok') else None

    def press(self, *names, frames=4):
        word = 0xFFFF
        for n in names:
            word &= ~PAD[n]
        return self.try_cmd({'cmd': 'press', 'buttons': word, 'frames': frames})

    def hold(self, *names):
        word = 0xFFFF
        for n in names:
            word &= ~PAD[n]
        # set_input holds until changed; release with 0xFFFF (clear_input drops the connection in this build).
        return self.try_cmd({'cmd': 'set_input', 'buttons': '0x%04X' % word})

    def release(self):
        return self.hold()

    def shot(self, path):
        return self.try_cmd({'cmd': 'screenshot_file', 'path': path}, 30)

    def read_u8(self, addr):
        r = self.try_cmd({'cmd': 'read_ram', 'addr': '0x%08X' % addr, 'len': 1})
        return int(r['hex'], 16) if r.get('ok') else None

    def read_u32(self, addr):
        r = self.try_cmd({'cmd': 'read_ram', 'addr': '0x%08X' % addr, 'len': 4})
        return int.from_bytes(bytes.fromhex(r['hex']), 'little') if r.get('ok') else None


# ---- PNG check (is the screen more than one flat colour?) ----------------------------------------------------
def png_stats(path):
    """Return (distinct colours seen, share of the most common colour) for an 8-bit RGB/RGBA PNG, or None."""
    try:
        data = open(path, 'rb').read()
    except OSError:
        return None
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        return None
    pos, idat, w = 8, b'', 0
    while pos < len(data):
        n, kind = struct.unpack('>I4s', data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + n]
        if kind == b'IHDR':
            w, h, depth, ctype = struct.unpack('>IIBB', body[:10])
            if depth != 8 or ctype not in (2, 6):
                return None
            bpp = 3 if ctype == 2 else 4
        elif kind == b'IDAT':
            idat += body
        pos += 12 + n
    raw = zlib.decompress(idat)
    stride = w * bpp
    prev = bytearray(stride)
    counts = {}
    for y in range(h):
        f = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for i in range(stride):
            a = line[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            if f == 1:
                line[i] = (line[i] + a) & 255
            elif f == 2:
                line[i] = (line[i] + b) & 255
            elif f == 3:
                line[i] = (line[i] + (a + b) // 2) & 255
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        prev = line
        if y % 2 == 0:
            for x in range(0, w, 2):
                k = bytes(line[x * bpp:x * bpp + 3])
                counts[k] = counts.get(k, 0) + 1
    total = sum(counts.values()) or 1
    return len(counts), max(counts.values()) / total if counts else 1.0


# ---- sandbox build ------------------------------------------------------------------------------------------
def run_cmd(args, **kw):
    say('  $', ' '.join(str(a) for a in args))
    return subprocess.run(args, **kw)


def deps_commit(src, name):
    p = os.path.join(src, 'psxrecomp', 'third_party', 'deps.manifest')
    for line in open(p):
        parts = line.split()
        if parts and parts[0] == name:
            m = re.search(r'([0-9a-f]{40})', line)
            if m:
                return m.group(1)
    return None


def cmd_sandbox(a):
    game = os.path.abspath(a.game_dir)
    src = os.path.join(game, 'RecompData', 'build', 'source')
    pp = os.path.join(os.path.abspath(a.work), 'pp-disc')
    if not os.path.isdir(pp):
        sys.exit('no pp-disc/ in %s (extract the pp-work pack there and run its tools/setup.py)' % a.work)
    say('== sandbox: source copy in', src)
    if os.path.isdir(src) and not a.keep_source:
        shutil.rmtree(src)
    if not os.path.isdir(src):
        os.makedirs(os.path.dirname(src), exist_ok=True)
        # A fresh clone of this checkout's HEAD (committed work only), then the pinned submodules.
        if run_cmd(['git', 'clone', '-q', '--no-local', REPO, src]).returncode:
            sys.exit('could not copy the repository')
        head = subprocess.run(['git', '-C', REPO, 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
        run_cmd(['git', '-C', src, 'checkout', '-q', head])
        for sm in ('psxrecomp', 'recomp-ui'):
            url = subprocess.run(['git', '-C', REPO, 'config', '-f', '.gitmodules', 'submodule.%s.url' % sm],
                                 capture_output=True, text=True).stdout.strip()
            if url:
                run_cmd(['git', '-C', src, 'config', 'submodule.%s.url' % sm, url])
        if run_cmd(['git', '-C', src, 'submodule', 'update', '--init', '--recursive']).returncode:
            sys.exit('submodule update failed')
        for root, dirs, files in os.walk(src):      # the build expects a plain folder, as the updater leaves it
            for n in list(dirs) + files:
                if n == '.git':
                    p = os.path.join(root, n)
                    shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
            dirs[:] = [d for d in dirs if d != '.git']
    disc_dir = os.path.join(game, 'Disc')
    os.makedirs(disc_dir, exist_ok=True)
    image = os.path.join(disc_dir, 'pp-test.bin')
    cue = os.path.join(disc_dir, 'pp-test.cue')
    if not os.path.isfile(cue) or a.new_image:
        say('== test disc image from the packs')
        r = run_cmd([sys.executable, '-I', os.path.join(REPO, 'tools', 'build', 'packs_to_test_image.py'), pp, image],
                    capture_output=True, text=True)
        say(r.stdout.strip()[-400:])
        if r.returncode or not os.path.isfile(cue):
            sys.exit('packs_to_test_image.py failed:\n' + r.stderr[-2000:])
    md5 = hashlib.md5()
    with open(image, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 22), b''):
            md5.update(chunk)
    md5 = md5.hexdigest()
    say('== test image md5', md5, '-> the copy\'s game.toml and aot/overlays.json (never commit these copies)')
    t = os.path.join(src, 'game.toml')
    s = open(t).read()
    if md5 not in s and REAL_MD5 not in s:
        sys.exit('game.toml has no known_md5 to swap (layout changed?)')
    s = s.replace(REAL_MD5, md5)
    s = re.sub(r'known_sha1 = \[[^\]]*\]\n', '', s)
    s = re.sub(r'known_crc32 = \[[^\]]*\]\n', '', s)
    open(t, 'w').write(s)
    o = os.path.join(src, 'aot', 'overlays.json')
    text = open(o).read()           # read first: opening for writing empties the file
    if md5 not in text and REAL_MD5 not in text:
        sys.exit('aot/overlays.json has no disc md5 to swap (layout changed?)')
    open(o, 'w').write(text.replace(REAL_MD5, md5))
    env = dict(os.environ)
    webp = a.libwebp or os.environ.get('PSX_LIBWEBP_SOURCE_DIR')
    if not webp:
        webp = os.path.join(game, 'RecompData', 'build', 'libwebp-src')
        commit = deps_commit(src, 'psx_libwebp')
        if not os.path.isdir(os.path.join(webp, '.git')):
            say('== libwebp with git (codeload.github.com is blocked in the sandbox)')
            run_cmd(['git', 'clone', '-q', 'https://github.com/webmproject/libwebp', webp])
        if commit:
            run_cmd(['git', '-C', webp, 'checkout', '-q', commit])
    env['PSX_LIBWEBP_SOURCE_DIR'] = os.path.abspath(webp)
    say('== scripts/linux/build.sh (first run ~25 min, later ones a few)')
    r = run_cmd(['bash', os.path.join(src, 'scripts', 'linux', 'build.sh'), game, '--disc', cue], env=env)
    exe = os.path.join(game, 'RecompData', 'linux', EXE_NAME)
    if r.returncode or not os.path.isfile(exe):
        sys.exit('build failed (log in %s)' % os.path.join(game, 'RecompData', 'build', 'logs'))
    say('== built', exe)


# ---- content packs ------------------------------------------------------------------------------------------
def cmd_content(a):
    work = os.path.abspath(a.work)
    out = os.path.abspath(a.content)
    os.makedirs(os.path.join(out, 'pp-stages'), exist_ok=True)
    py = [sys.executable, '-I']
    t = os.path.join(REPO, 'tools')
    pp = os.path.join(work, 'pp-disc')
    ok = True

    def step(name, args):
        nonlocal ok
        say('==', name)
        r = subprocess.run(py + args, capture_output=True, text=True)
        tail = [l for l in r.stdout.splitlines() if l.startswith(('wrote', 'MoA stage'))]
        for l in tail[-6:]:
            say('  ', l)
        # The importers end with a non-zero code whenever they refuse a mission or stage they aren't sure of; that
        # is normal. Only a Python error, or nothing written at all, stops the test run.
        wrote = re.search(r'^(wrote [1-9]|MoA stage \d+ -> recomp stage \d+: [1-9])', r.stdout, re.M)
        if 'Traceback' in r.stderr or not wrote:
            ok = False
            say('   FAILED (exit %d):' % r.returncode, (r.stderr or r.stdout)[-1500:])
        elif r.returncode:
            refused = len(re.findall(r'NOT converted|not converted|refus', r.stdout))
            say('   (exit %d: %s refused, as expected for undecided ones)' % (r.returncode, refused or 'some'))
        return r

    if os.path.isdir(os.path.join(work, 'ac1-disc')):
        step('AC1 missions', [os.path.join(t, 'ac1import', 'ac1import.py'), '--ac1', os.path.join(work, 'ac1-disc'),
                              '--pp', pp, '--out', out, '--slots', ','.join(map(str, range(1, 70)))])
    else:
        say('== AC1 missions: no ac1-disc/ in', work, '(skipped)')
    if os.path.isdir(os.path.join(work, 'ma-disc')) and os.path.isfile(os.path.join(t, 'moaimport', 'moaimport.py')):
        step('MoA missions', [os.path.join(t, 'moaimport', 'moaimport.py'), '--moa', os.path.join(work, 'ma-disc'),
                              '--pp', pp, '--out', out, '--missions', ','.join(map(str, range(20)))])
    else:
        say('== MoA missions: no ma-disc/ or no tools/moaimport on this branch (skipped)')
    stages = os.path.join(out, 'pp-stages')
    a2v = os.path.join(t, 'stageimport', 'arena_to_vs.py')
    if os.path.isfile(a2v):
        for s in range(30, 40):
            args = [a2v, '--work', work, '--stage', str(s), '--out', stages, '--replay']
            if s == 31:
                args.append('--from-link')       # Sundown Desert: its arena file is built for another engine
            r = subprocess.run(py + args, capture_output=True, text=True)
            say('== PP stage %d for versus: %s' % (s, 'built' if r.returncode == 0 else 'not built (%s)' %
                ((r.stderr or r.stdout).strip().splitlines() or ['?'])[-1][:120]))
    msp = os.path.join(t, 'stageimport', 'moa_stage_pack.py')
    if os.path.isdir(os.path.join(work, 'ma-disc')) and os.path.isfile(msp):
        step('MoA stages', [msp, '--work', work, '--out', stages])
    else:
        say('== MoA stages: no ma-disc/ or no moa_stage_pack.py on this branch (skipped)')
    for g, f in SWITCH_FILES.items():           # a test switch left on would turn every run into one item
        p = os.path.join(out, g, f)
        if os.path.exists(p):
            os.remove(p)
            say('   removed leftover test switch', p)
    if not ok:
        sys.exit('content: an importer failed (above)')


# ---- what to play -------------------------------------------------------------------------------------------
def pack_missions(content, game, first, last):
    """Mission numbers whose code file (a2-e<5k>.bin) is in the pack and listed in pack.txt."""
    p = os.path.join(content, game, 'pack.txt')
    if not os.path.isfile(p):
        return []
    names = {l.split()[0] for l in open(p).read().splitlines()[1:] if l.strip()}
    out = []
    for n in names:
        m = re.fullmatch(r'a2-e(\d+)\.bin', n)
        if m and int(m.group(1)) % 5 == 0:
            k = int(m.group(1)) // 5
            if first <= k - (50 if game == 'ac1' else 20) <= last:
                out.append(k - (50 if game == 'ac1' else 20))
    return sorted(out)


def built_stages(content):
    d = os.path.join(content, 'pp-stages')
    out = [s for s in PICKED_PP_STAGES if s < 30]
    for s in range(30, 40):
        if os.path.isfile(os.path.join(d, 'a2-e%d.bin' % (5 * s + 1))):
            out.append(s)
    t = os.path.join(d, 'moa-stages.txt')
    if os.path.isfile(t):
        for l in open(t):
            p = l.split()
            if p and p[0].isdigit():
                out.append(int(p[0]))
    return sorted(set(out))


def plan(content, only):
    items = [('ac1', n) for n in pack_missions(content, 'ac1', 1, 69)]
    items += [('moa', n) for n in pack_missions(content, 'moa', 0, 19)]
    items += [('stage', n) for n in built_stages(content)]
    if only:
        want = set()
        for spec in only:
            kind, _, nums = spec.partition(':')
            for n in nums.split(','):
                if n:
                    want.add((kind, int(n)))
            if not nums:
                want |= {i for i in items if i[0] == kind}
        missing = want - set(items)
        if missing:
            say('not in the packs, skipped:', ', '.join('%s %d' % m for m in sorted(missing)))
        items = [i for i in items if i in want]
    return items


# ---- one run ------------------------------------------------------------------------------------------------
class Run:
    # Games started at the same moment from one folder can trip over each other's mod state file ("cannot publish
    # state"), so starts go one at a time, and a start refused that way is tried again.
    start_lock = None

    def __init__(self, a, kind, num, port):
        self.a, self.kind, self.num, self.port = a, kind, num, port
        self.id = '%s-%02d' % (kind, num)
        self.dir = os.path.join(os.path.abspath(a.out), 'runs', self.id)
        self.log_path = os.path.join(self.dir, 'game-log.txt')
        self.shots, self.notes, self.fail = [], [], []
        self.proc = None
        self.dbg = Debug(port)
        self.frames = {}
        self.t0 = time.time()
        self.end_seen = False

    def log_text(self):
        try:
            return open(self.log_path, 'rb').read().decode('utf-8', 'replace')
        except OSError:
            return ''

    def alive(self):
        return self.proc is not None and self.proc.poll() is None

    def content_overlay(self):
        """A content folder of links to the real packs, with only this run's test switch on."""
        src = os.path.abspath(self.a.content)
        dst = os.path.join(self.dir, 'content')
        for g in ('ac1', 'moa', 'pp-stages'):
            s = os.path.join(src, g)
            if not os.path.isdir(s):
                continue
            os.makedirs(os.path.join(dst, g), exist_ok=True)
            for n in os.listdir(s):
                if n != SWITCH_FILES[g]:
                    os.symlink(os.path.join(s, n), os.path.join(dst, g, n))
        g = {'ac1': 'ac1', 'moa': 'moa', 'stage': 'pp-stages'}[self.kind]
        os.makedirs(os.path.join(dst, g), exist_ok=True)
        with open(os.path.join(dst, g, SWITCH_FILES[g]), 'w') as f:
            f.write('%d\n' % self.num)
        return dst

    def start(self):
        import threading
        if Run.start_lock is None:
            Run.start_lock = threading.Lock()
        with Run.start_lock:
            for attempt in range(3):
                if attempt:
                    self.fail = [f for f in self.fail if 'while starting' not in f]
                    time.sleep(3)
                if self.start_once():
                    return True
                if 'cannot publish state' not in self.log_text():
                    return False
                self.notes.append('start refused once (mod state file busy), tried again')
            return False

    def start_once(self):
        if self.proc is not None:
            self.logf.close()
            self.proc = None
        if os.path.isdir(self.dir):
            shutil.rmtree(self.dir)
        os.makedirs(os.path.join(self.dir, 'memcard'))
        content = self.content_overlay()
        env = dict(os.environ)
        env.update({'ACG1PLUS_START': 'vs' if self.kind == 'stage' else 'new',
                    'ACG1PLUS_CONTENT_DIR': content, 'PSX_DEBUG_SERVER': '1'})
        exe = os.path.join(os.path.abspath(self.a.game_dir), 'RecompData', 'linux', EXE_NAME)
        args = [exe, '--headless', '--disc', self.a.disc, '--debug-port', str(self.port),
                '--memcard-dir', os.path.join(self.dir, 'memcard')]
        self.logf = open(self.log_path, 'wb')
        self.proc = subprocess.Popen(args, cwd=os.path.dirname(exe), env=env, stdout=self.logf,
                                     stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
        end = time.time() + self.a.boot_timeout
        while time.time() < end:
            if not self.alive():
                return self.bad('the game closed while starting (exit %s)' % self.proc.returncode)
            if self.dbg.try_cmd({'cmd': 'ping'}, 5).get('ok') and (self.dbg.frame() or 0) > 0:
                return True
            time.sleep(1)
        return self.bad('the debug server never answered (%d s)' % self.a.boot_timeout)

    def bad(self, why):
        self.fail.append(why)
        return False

    def shot(self, label):
        p = os.path.join(self.dir, '%02d-%s.png' % (len(self.shots) + 1, label))
        r = self.dbg.shot(p)
        if r.get('ok') and os.path.isfile(p):
            st = png_stats(p)
            self.shots.append({'file': os.path.relpath(p, os.path.abspath(self.a.out)), 'label': label,
                               'colours': st[0] if st else None,
                               'flat': round(st[1], 3) if st else None})
        else:
            self.notes.append('screenshot "%s" failed: %s' % (label, r.get('err') or r.get('error')))

    def wait_log(self, pattern, seconds, poke=None, every=2.0):
        """Wait for a log line; optionally press a button every few seconds while waiting."""
        end = time.time() + seconds
        rx = re.compile(pattern)
        while time.time() < end:
            if rx.search(self.log_text()):
                return True
            if not self.alive():
                return False
            if poke:
                self.dbg.press(poke)
            time.sleep(every)
        return bool(rx.search(self.log_text()))

    def why_not(self, pattern):
        """The game's own log lines that explain a failed load, if any."""
        lines = [m.group(1) for m in re.finditer(pattern, self.log_text())]
        lines = [l for l in lines if 'from the pack' not in l]
        return (': game says "%s"' % '"; "'.join(dict.fromkeys(lines[-3:]))) if lines else ''

    def nav(self, steps):
        for s in steps:
            if not self.alive():
                return False
            if isinstance(s, (int, float)):
                time.sleep(s)
            else:
                self.dbg.press(s)
                time.sleep(0.7)
        return True

    # -- a mission: New Game -> hub -> MISSION -> first mission -> briefing -> the imported mission
    def mission(self):
        game = self.kind
        if not self.wait_log(r'acg\.start\.new_name_entry', 60):
            return self.bad('New Game did not reach the name entry')
        time.sleep(2)
        # name: Cross (a letter), Start (to END), Cross (OK); then the opening text pages -> hub (GARAGE)
        self.nav(['cross', 1, 'start', 1, 'cross', 2, 'cross', 1.5, 'cross', 1.5, 'cross', 3])
        # hub: GARAGE -> right x4 = MISSION -> list -> first request -> briefing pages
        self.nav(['right', 0.3, 'right', 0.3, 'right', 0.3, 'right', 1.0, 'cross', 2, 'cross', 2])
        loaded = r'\[acg missions\] %s mission %d from the pack' % (game, self.num)
        if not self.wait_log(loaded, self.a.load_timeout, poke='cross', every=2.0):
            if re.search(r'\[acg missions\] %s mission \d+ from the pack' % game, self.log_text()):
                return self.bad('a different %s mission loaded' % game.upper())
            if not self.alive():
                return self.bad('the game closed before the mission loaded (exit %s)' % self.proc.returncode)
            self.shot('no-load')
            return self.bad('the mission never loaded from the pack (%d s of briefing presses)%s'
                            % (self.a.load_timeout, self.why_not(r'\[acg missions\] (%s .*|test switch.*)' % game)))
        self.notes.append('loaded from the pack')
        return self.play(forward='up')

    # -- a stage: versus menu -> VS START -> the test switch puts the match on the stage
    def stage(self):
        if 30 <= self.num < 40 and self.num not in PICKED_PP_STAGES:
            self.notes.append('not one of the owner\'s picked stages (built, so played anyway)')
        if not self.wait_log(r'acg\.start\.vs_menu', 60):
            return self.bad('the versus menu did not open')
        time.sleep(2)
        if self.num >= 30:
            pat = r'\[acg stages\] versus stage %d from content/pp-stages/a2-e%d\.bin' % (self.num, 5 * self.num + 1)
            if not self.wait_log(pat, self.a.load_timeout, poke='cross', every=2.0):
                if not self.alive():
                    return self.bad('the game closed before the stage loaded (exit %s)' % self.proc.returncode)
                self.shot('no-load')
                return self.bad('the stage code never loaded from content/pp-stages'
                                + self.why_not(r'\[acg stages\] (.*not built.*|.*not in the MoA.*|.*too short.*)'))
            self.notes.append('stage files from content/pp-stages')
        else:
            self.wait_log(r'versus test switch', self.a.load_timeout, poke='cross', every=2.0)
            self.nav([4])
        got = None
        end = time.time() + 20
        while time.time() < end and self.alive():
            got = self.dbg.read_u8(VS_STAGE_BYTE)
            if got == self.num:
                break
            time.sleep(1)
        if got != self.num:
            return self.bad('versus stage byte is %s, not %d' % (got, self.num))
        return self.play(forward='up')

    def ended(self, when):
        """Missions only: note the first time the mission's end code is set (results screen, mission over)."""
        if self.kind == 'stage' or self.end_seen:
            return
        code = self.dbg.read_u32(END_CODE)
        if code:
            self.end_seen = True
            self.notes.append('mission ended by %s (end code %d): results screen, not a crash' % (when, code))

    def sleep_watch(self, seconds, when):
        end = time.time() + seconds
        while time.time() < end and self.alive():
            time.sleep(min(2.0, max(0.0, end - time.time())))
            if self.alive():
                self.ended(when)

    def play(self, forward):
        self.end_seen = False
        if self.kind != 'stage':
            code = self.dbg.read_u32(END_CODE)
            if code:
                self.notes.append('end code already %d at the load (stale results record?)' % code)
                self.end_seen = True
        self.sleep_watch(self.a.settle, 'the first picture')
        if not self.alive():
            return self.bad('the game closed right after loading (exit %s)%s' % (
                self.proc.returncode, self.why_not(r'(psxrecomp runtime: execution completed, PC=0x[0-9A-Fa-f]+)')))
        self.frames['start'] = self.dbg.frame()
        self.shot('start')
        self.dbg.hold(forward, 'square')       # walk forward and fire
        self.sleep_watch(self.a.play / 2, 'the second picture')
        if self.alive():
            self.dbg.release()
            self.shot('moving')
        self.dbg.hold('left', 'square')        # turn and fire
        self.sleep_watch(self.a.play / 2, 'the end')
        if self.alive():
            self.dbg.release()
        self.sleep_watch(self.a.idle, 'the end')
        if not self.alive():
            return self.bad('the game closed while playing (exit %s)%s' % (
                self.proc.returncode, self.why_not(r'(psxrecomp runtime: execution completed, PC=0x[0-9A-Fa-f]+)')))
        self.frames['end'] = self.dbg.frame()
        self.shot('end')
        dark = [x for x in self.shots if x['colours'] is not None and x['colours'] < 40]
        if self.shots and len(dark) == len(self.shots):
            self.notes.append('every picture has under 40 colours (dark or empty view? look at it)')
        f0, f1 = self.frames.get('start'), self.frames.get('end')
        if f0 is None or f1 is None:
            return self.bad('debug server stopped answering (hang?)')
        if f1 - f0 < self.a.min_frames:
            return self.bad('only %d frames in %d s (hang or crawl)' % (f1 - f0, self.a.play + self.a.idle))
        flat = [s for s in self.shots if s['label'] in ('moving', 'end') and s['flat'] is not None and s['flat'] > 0.97]
        if len(flat) == 2:
            return self.bad('the screen is one flat colour (black screen?)')
        return True

    def finish(self):
        if self.alive():
            self.dbg.try_cmd({'cmd': 'quit'}, 5)
            try:
                self.proc.wait(10)
            except subprocess.TimeoutExpired:
                os.killpg(self.proc.pid, signal.SIGKILL)
                self.proc.wait(10)
        if self.proc is not None:
            self.logf.close()
        log = self.log_text()
        for rx, what in ((r'\[crash\]|SIGSEGV|Segmentation fault|access violation', 'crash text in the log'),
                         (r'dispatch miss', 'dispatch miss in the log')):
            if re.search(rx, log, re.I):
                self.notes.append(what)
        acg = [l for l in log.splitlines() if l.startswith('[acg')]
        with open(os.path.join(self.dir, 'acg-lines.txt'), 'w') as f:
            f.write('\n'.join(acg) + '\n')
        shutil.rmtree(os.path.join(self.dir, 'content'), ignore_errors=True)
        f0, f1 = self.frames.get('start'), self.frames.get('end')
        return {'id': self.id, 'kind': self.kind, 'num': self.num, 'ok': not self.fail,
                'fail': self.fail, 'notes': self.notes, 'shots': self.shots,
                'frames': (f1 - f0) if f0 is not None and f1 is not None else None,
                'seconds': round(time.time() - self.t0, 1), 'log': os.path.relpath(self.log_path,
                                                                                    os.path.abspath(self.a.out))}

    def go(self):
        try:
            if self.start():
                (self.stage if self.kind == 'stage' else self.mission)()
        except Exception as e:      # a tool fault must not stop the other runs
            self.fail.append('test-run error: %r' % e)
        return self.finish()


# ---- report -------------------------------------------------------------------------------------------------
KIND_NAME = {'ac1': 'AC1 slot', 'moa': 'MoA mission', 'stage': 'Stage'}


def write_report(a, results, started):
    out = os.path.abspath(a.out)
    base = {}
    if a.baseline and os.path.isfile(a.baseline):
        for r in json.load(open(a.baseline)).get('results', []):
            base[r['id']] = r['ok']
    for r in results:
        if r['id'] in base:
            r['change'] = '' if base[r['id']] == r['ok'] else ('fixed' if r['ok'] else 'NEW FAIL')
        elif base:
            r['change'] = 'new'
    npass = sum(r['ok'] for r in results)
    meta = {'started': started, 'finished': time.strftime('%Y-%m-%d %H:%M:%S'), 'passed': npass,
            'failed': len(results) - npass, 'settings': {k: getattr(a, k) for k in
                                                         ('play', 'idle', 'settle', 'min_frames', 'load_timeout')}}
    try:
        meta['commit'] = subprocess.run(['git', '-C', REPO, 'rev-parse', '--short', 'HEAD'], capture_output=True,
                                        text=True).stdout.strip()
    except OSError:
        pass
    json.dump({'meta': meta, 'results': results}, open(os.path.join(out, 'report.json'), 'w'), indent=1)

    md = ['# Test run %s' % meta['finished'], '',
          '**%d passed, %d failed** of %d (repo %s). Pass = loaded from the pack (missions) or on the right stage '
          '(versus), still running after %d s of walking/firing and %d s idle, frame counter moving, screen not one '
          'flat colour.' % (npass, len(results) - npass, len(results), meta.get('commit', '?'), a.play, a.idle), '']
    fails = [r for r in results if not r['ok']]
    if fails:
        md += ['## Failed', '']
        md += ['- **%s %d**: %s' % (KIND_NAME[r['kind']], r['num'], '; '.join(r['fail'])) for r in fails]
        md.append('')
    if base:
        ch = [r for r in results if r.get('change')]
        md += ['## Changed since the baseline', '']
        md += ['- %s %d: %s' % (KIND_NAME[r['kind']], r['num'], r['change']) for r in ch] or ['- nothing']
        md.append('')
    md += ['## All', '', '| Item | Result | Frames | Notes | Pictures |', '|---|---|---|---|---|']
    for r in results:
        res = ('PASS' if r['ok'] else 'FAIL') + (' (%s)' % r['change'] if r.get('change') else '')
        pics = ' '.join('[%s](%s)' % (s['label'], s['file']) for s in r['shots'])
        md.append('| %s %d | %s | %s | %s | %s |' % (KIND_NAME[r['kind']], r['num'], res,
                                                    r['frames'] if r['frames'] is not None else '-',
                                                    '; '.join(r['fail'] + r['notes']), pics))
    open(os.path.join(out, 'report.md'), 'w').write('\n'.join(md) + '\n')

    cards = []
    for r in results:
        imgs = ''.join('<img src="%s" title="%s">' % (html.escape(s['file']), html.escape(s['label']))
                       for s in r['shots'])
        cards.append('<div class="c %s"><b>%s %d</b> %s<br><small>%s</small><div>%s</div></div>' % (
            'ok' if r['ok'] else 'bad', KIND_NAME[r['kind']], r['num'], 'PASS' if r['ok'] else 'FAIL',
            html.escape('; '.join(r['fail'] + r['notes'] + ([r['change']] if r.get('change') else []))), imgs))
    open(os.path.join(out, 'index.html'), 'w').write(
        '<!DOCTYPE html><meta charset="utf-8"><title>ACG1PLUS test run</title><style>body{font:14px sans-serif;'
        'background:#111;color:#ddd}.c{display:inline-block;margin:6px;padding:6px;border:2px solid #444;'
        'vertical-align:top;max-width:500px}.ok{border-color:#2a6}.bad{border-color:#c33}img{width:160px;'
        'margin:2px}</style><h1>Test run %s: %d passed, %d failed</h1>%s' % (
            html.escape(meta['finished']), npass, len(results) - npass, ''.join(cards)))
    return npass, len(results) - npass


def cmd_run(a):
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    exe = os.path.join(os.path.abspath(a.game_dir), 'RecompData', 'linux', EXE_NAME)
    if not os.path.isfile(exe):
        sys.exit('no game at %s (run the sandbox step first)' % exe)
    if not a.disc:
        a.disc = os.path.join(os.path.abspath(a.game_dir), 'Disc', 'pp-test.cue')
    a.disc = os.path.abspath(a.disc)
    if not os.path.isfile(a.disc):
        sys.exit('no disc .cue at %s (--disc)' % a.disc)
    items = plan(os.path.abspath(a.content), a.only)
    if not items:
        sys.exit('nothing to play: no packs in %s (run the content step first)' % a.content)
    say('== playing %d items: %s' % (len(items), ' '.join('%s:%d' % i for i in items)))
    started = time.strftime('%Y-%m-%d %H:%M:%S')
    results, queue, active = [], list(items), {}
    import threading
    lock = threading.Lock()

    def worker(slot):
        while True:
            with lock:
                if not queue:
                    return
                kind, num = queue.pop(0)
            r = Run(a, kind, num, a.port + slot).go()
            with lock:
                results.append(r)
                say('  %-9s %s  %s' % (r['id'], 'PASS' if r['ok'] else 'FAIL',
                                       '; '.join(r['fail'] + r['notes'])))
                write_report(a, sorted(results, key=lambda r: (list(KIND_NAME).index(r['kind']), r['num'])),
                             started)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(max(1, a.jobs))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    results.sort(key=lambda r: (list(KIND_NAME).index(r['kind']), r['num']))
    npass, nfail = write_report(a, results, started)
    say('== %d passed, %d failed. Report: %s' % (npass, nfail, os.path.join(out, 'report.md')))
    return 1 if nfail else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='step', required=True)

    def build_args(p):
        p.add_argument('--work', required=True, help='folder with pp-disc/ (and ac1-disc/, ma-disc/)')
        p.add_argument('--game-dir', required=True, help='throwaway game folder for the build')
        p.add_argument('--libwebp', help='libwebp source checkout (else cloned with git)')
        p.add_argument('--keep-source', action='store_true', help='reuse the source copy already in the game folder')
        p.add_argument('--new-image', action='store_true', help='make the test disc image again')

    def run_args(p, content_required=True, game_dir=True):
        if game_dir:
            p.add_argument('--game-dir', required=True)
        p.add_argument('--content', required=content_required, help='content folder with ac1/, moa/, pp-stages/')
        p.add_argument('--out', required=True, help='report folder')
        p.add_argument('--disc', help='.cue to boot (default: GAME/Disc/pp-test.cue)')
        p.add_argument('--only', nargs='*', help='e.g. ac1:1,3 moa stage:42,49 (default: everything in the packs)')
        p.add_argument('--jobs', type=int, default=1, help='games at once (each one uses about one core)')
        p.add_argument('--port', type=int, default=4370, help='first debug port')
        p.add_argument('--play', type=int, default=20, help='seconds of walking and firing')
        p.add_argument('--idle', type=int, default=10, help='seconds standing still after that')
        p.add_argument('--settle', type=int, default=8, help='seconds to wait after the load before playing')
        p.add_argument('--min-frames', type=int, default=150, help='frames the game must advance while playing')
        p.add_argument('--load-timeout', type=int, default=60, help='seconds to wait for the mission or stage load')
        p.add_argument('--boot-timeout', type=int, default=90)
        p.add_argument('--baseline', help='an earlier report.json to compare with')

    build_args(sub.add_parser('sandbox', help='build the headless game in a throwaway folder'))
    p = sub.add_parser('content', help='run the importers')
    p.add_argument('--work', required=True)
    p.add_argument('--content', required=True)
    run_args(sub.add_parser('run', help='play everything and write the report'))
    p = sub.add_parser('all', help='sandbox + content + run')
    build_args(p)
    run_args(p, content_required=False, game_dir=False)
    a = ap.parse_args()
    if a.step == 'sandbox':
        cmd_sandbox(a)
    elif a.step == 'content':
        cmd_content(a)
    elif a.step == 'run':
        sys.exit(cmd_run(a))
    else:
        if not a.content:
            a.content = os.path.join(os.path.abspath(a.game_dir), 'RecompData', 'content')
        cmd_sandbox(a)
        cmd_content(a)
        sys.exit(cmd_run(a))


if __name__ == '__main__':
    main()
