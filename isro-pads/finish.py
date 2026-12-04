"""Mix voice + sound effects + music bed, write Hinglish captions (ASS), and assemble the final 1080x1920 video.
Usage: python finish.py   (run with the gyaan-factory venv python)"""
import json, os, subprocess, numpy as np, soundfile as sf
HERE = os.path.dirname(os.path.abspath(__file__))
plan = json.load(open(f'{HERE}/plan.json')); tl = json.load(open(f'{HERE}/timeline.json'))
durs = json.load(open(f'{HERE}/voice/durs.json')); words = json.load(open(f'{HERE}/voice/words.json'))
SR = 44100; N = int(tl['end'] * SR) + SR; mix = np.zeros(N); rng = np.random.default_rng(7)
starts = tl['starts']

def put(sig, t, gain=1.0):
    i = int(t * SR); j = min(N, i + len(sig)); mix[i:j] += sig[:j - i] * gain
def env(n, a, r):
    e = np.ones(n); a = int(a * SR); r = int(r * SR)
    e[:a] = np.linspace(0, 1, a); e[-r:] = np.linspace(1, 0, r); return e
def lowpass(x, k):
    return np.convolve(x, np.ones(k) / k, mode='same')
def rumble(d=4.5):   # rocket ignition roar
    n = int(d * SR); x = lowpass(rng.standard_normal(n), 60) * 6
    return x * env(n, 0.15, 2.5)
def whoosh(d=0.6):   # camera cut
    n = int(d * SR); x = rng.standard_normal(n); out = np.zeros(n)
    for k, seg in zip((40, 20, 8), np.array_split(np.arange(n), 3)):
        out[seg] = lowpass(x, k)[seg]
    return out * np.sin(np.linspace(0, np.pi, n)) * 0.9
def pop(f=880, d=0.18):  # pin pop
    t = np.arange(int(d * SR)) / SR
    return np.sin(2 * np.pi * f * t * (1 + 2 * t)) * np.exp(-t * 22) * 0.6

# voice
for i, d in enumerate(durs):
    a, sr = sf.read(f'{HERE}/voice/l{i}.wav')
    if a.ndim > 1: a = a.mean(1)
    put(a, starts[i], 1.0)

def wt(i, key):
    for w in words[i] or []:
        if key in w['w']: return starts[i] + w['t']
    return starts[i] + durs[i] * 0.5
# sound effects (times match build.py)
for t in [1.0, starts[0] + 0.8, wt(0, 'चार') + 0.3, starts[0] + durs[0] + 0.8]: put(rumble(), t, 0.35)
cuts = [wt(0, 'चार'), starts[1] - 0.8, wt(1, 'चौथा'), starts[2] - 0.6, wt(2, 'SSLV'), starts[3] - 0.6,
        wt(3, 'गगनयान'), starts[4] - 0.6, wt(4, 'चाँद'), starts[5] - 0.6]
for t in cuts: put(whoosh(), max(0, t - 0.25), 0.25)
for t, f in [(starts[1] - 0.6, 660), (starts[1] - 0.3, 660), (wt(1, 'तीसरा'), 990), (wt(1, 'चौथा'), 990)]: put(pop(f), t, 0.7)

# soft music bed: slow pad chords
t = np.arange(N) / SR; bed = np.zeros(N)
for k, root in enumerate([110, 98, 87.3, 98]):
    seg = (t >= k * 10) & (t < (k + 1) * 10 + 0.5)
    for m in (1, 1.5, 2, 2.5):
        bed[seg] += np.sin(2 * np.pi * root * m * t[seg]) / m
bed = lowpass(bed, 30) * 0.035 * np.clip(t / 2, 0, 1) * np.clip((tl['end'] - t) / 2, 0, 1)
mix += bed
mix = mix / max(1e-9, np.abs(mix).max()) * 0.9
sf.write(f'{HERE}/mix.wav', mix, SR)

# Hinglish captions: 3-word chunks spread over each line (inside safe area, y ≈ 1120)
def ts(x):
    h = int(x // 3600); m = int(x % 3600 // 60); s = x % 60; return f'{h}:{m:02d}:{s:05.2f}'
ass = ['[Script Info]', 'ScriptType: v4.00+', 'PlayResX: 1080', 'PlayResY: 1920', '',
       '[V4+ Styles]',
       'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding',
       'Style: Cap,DejaVu Sans,62,&H00FFFFFF,&H0000C8FF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,5,2,2,130,130,800,1', '',
       '[Events]', 'Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text']
for i, sc in enumerate(plan['scenes']):
    ws = sc['caption'].split(); chunks = [ws[k:k + 3] for k in range(0, len(ws), 3)]
    seg = durs[i] / len(chunks)
    for k, c in enumerate(chunks):
        a = starts[i] + k * seg; b = a + seg
        txt = ' '.join(c).upper()
        ass.append(f'Dialogue: 0,{ts(a)},{ts(b)},Cap,,0,0,0,,{{\\fad(80,60)}}{txt}')
open(f'{HERE}/captions.ass', 'w').write('\n'.join(ass) + '\n')

subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-framerate', str(tl['fps']), '-i', f'{HERE}/frames/f_%04d.png',
                '-i', f'{HERE}/mix.wav',
                '-vf', f"scale=1080:1920:flags=lanczos,unsharp=5:5:0.6,ass={HERE}/captions.ass",
                '-c:v', 'libx264', '-crf', '20', '-preset', 'medium', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '160k',
                '-shortest', f'{HERE}/isro_2_to_4_pads.mp4'], check=True)
print('done')
