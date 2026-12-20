#!/usr/bin/env bash
# ACG1PLUS co-op missions prototype: two game windows on this PC / Steam Deck joined by the emulated
# cable (docs/coop.md). Put this file next to "Start ACG1PLUS.sh" and run it:  bash coop-test.sh
# Window 1 is the first controller (and the keyboard), window 2 the second controller. Both start
# straight in mission 0 (Eliminate Fugitive, or ACG1PLUS_START_MISSION); player 2 joins a few seconds in.
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GAME_DIR="$ROOT/RecompData/linux"
GAME="$GAME_DIR/ACG1PLUS_Game"
if [ ! -x "$GAME" ]; then
    echo "The game is not built yet. Build it first, then keep this file next to \"Start ACG1PLUS.sh\"."
    exit 1
fi
mkdir -p "$ROOT/Memory Card/coop-p2"
cd "$GAME_DIR" || exit 1
export ACG1PLUS_COOP=1 ACG1PLUS_START=mission ACG1PLUS_START_MISSION="${ACG1PLUS_START_MISSION:-0}"
"$GAME" --memcard-dir "$ROOT/Memory Card" --net-slot 0 --net-input-player 0 \
    --net-bind 127.0.0.1:7777 --net-peer 127.0.0.1:7778 &
sleep 2
"$GAME" --memcard-dir "$ROOT/Memory Card/coop-p2" --net-slot 1 --net-input-player 1 \
    --net-bind 127.0.0.1:7778 --net-peer 127.0.0.1:7777 &
wait
