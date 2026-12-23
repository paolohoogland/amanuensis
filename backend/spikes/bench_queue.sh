#!/usr/bin/env bash
set -u
B=data/bench
R=../docs/spikes/07-separation
sep() { uv run python spikes/bench_separate.py $B "$@" 2>&1 | grep -E "^[a-z_0-9]+ on |Error|error:"; }
notes() { uv run python spikes/bench_notes.py $B "$@" 2>&1 | grep -E "^done|Error|error:"; }
small() {
  uv run --with piano-transcription-inference python spikes/bench_specialists.py $B "$@" 2>&1 |
    grep -E "^done|Error|error:"
}
sep htdemucs_6s own
sep sw own
small --sources sw htdemucs_6s --sets own
notes --source mix --sets own
uv run python spikes/bench_listen.py $B --page $R/listen
sep htdemucs_6s band real_guitar --limit 12
sep sw band real_guitar --limit 12
small --sources truth htdemucs_6s sw --limit 12
notes --source sw --hint --limit 12
notes --source htdemucs_6s --hint --limit 12
notes --source mix --limit 12
[ -e $B/weights/muscriptor-large/model.safetensors ] ||
  uv run python spikes/bench_halve.py large $B/weights/muscriptor-large
notes --size large --source mix --limit 6
notes --size large --source sw --hint --limit 6
notes --size large --source truth --hint --limit 6
sep becruily_guitar band real_guitar --limit 12
sep denoise_sw band real_guitar --limit 6
for v in original mp3_128 mp3_64; do
  for m in htdemucs_6s sw; do sep $m studio_guitar_$v studio_bass_$v --limit 16; done
done
notes --source truth --hint --limit 12
notes --source mix --hint --limit 12
rm -f $R/audio.csv
uv run python spikes/bench_audio.py $B --out $R/audio.csv
uv run python spikes/bench_score_notes.py $B --out $R/notes.csv
uv run python spikes/bench_mistakes.py $B --out $R/mistakes.csv
echo QUEUE FINISHED
