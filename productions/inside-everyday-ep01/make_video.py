"""Build Inside Everyday episode 1 from ElevenLabs narration.

Usage:  python make_video.py <voice_dir> <output_dir>
voice_dir holds NN-<scene>.mp3 and NN-<scene>.json (ElevenLabs with-timestamps alignment).
Needs: ffmpeg on PATH (or FFMPEG env var), pip packages pycairo numpy soundfile.
"""
import json, os, re, subprocess, sys, shutil
from concurrent.futures import ThreadPoolExecutor
import numpy as np, soundfile as sf

BASE = os.path.dirname(os.path.abspath(__file__))
WORK = os.environ.setdefault('EP_WORK', os.path.join(BASE, 'work'))
FF = os.environ.get('FFMPEG', 'ffmpeg')
FFPROBE = os.environ.get('FFPROBE') or os.path.join(os.path.dirname(FF), os.path.basename(FF).replace('ffmpeg', 'ffprobe'))
PY = sys.executable
sys.path.insert(0, BASE)
from script import SCENES

SR = 44100
GAP = 0.35


def run(args, **kw):
    print('>', ' '.join(str(a) for a in args[:6]), '...', flush=True)
    return subprocess.run(args, check=True, **kw)


def decode(mp3, wav):
    run([FF, '-y', '-loglevel', 'error', '-i', mp3, '-ac', '1', '-ar', str(SR), wav])
    a, _ = sf.read(wav, dtype='float32')
    return a


def build_voice(vdir):
    out, timeline, t = [], [], 0.0
    files = sorted(os.listdir(vdir))
    for n, (sid, text) in enumerate(SCENES):
        base = f'{n:02d}-{sid}'
        assert base + '.mp3' in files, f'missing {base}.mp3'
        a = decode(os.path.join(vdir, base + '.mp3'), os.path.join(WORK, f'v{n:02d}.wav'))
        al = json.load(open(os.path.join(vdir, base + '.json'), encoding='utf-8'))
        chars = ''.join(al['characters']); st = al['character_start_times_seconds']; en = al['character_end_times_seconds']
        sents = re.split(r'(?<=[.?!:])\s+', text.strip())
        caps, pos = [], 0
        for s in sents:
            i = chars.find(s[:12], pos)
            if i < 0: i = pos
            j = min(len(en) - 1, i + len(s) - 1)
            caps.append((t + st[i], t + en[j], s)); pos = j + 1
        dur = len(a) / SR
        out += [a, np.zeros(int(SR * GAP), np.float32)]
        timeline.append({'id': sid, 'start': t, 'end': t + dur + GAP, 'caps': caps})
        t += dur + GAP
    sf.write(os.path.join(WORK, 'narration.wav'), np.concatenate(out), SR)
    json.dump(timeline, open(os.path.join(WORK, 'timeline.json'), 'w'), indent=1)
    print('narration', round(t, 1), 's', flush=True)
    return timeline


def loud(path):
    r = subprocess.run([FF, '-hide_banner', '-i', path, '-af', 'ebur128', '-f', 'null', '-'], capture_output=True, text=True)
    lines = r.stderr.splitlines()
    for k, l in enumerate(lines):
        if 'Integrated loudness' in l:
            return float(lines[k + 1].split()[1])


def mix(vd, end):
    mi = loud(os.path.join(WORK, 'music.wav'))
    mg = -21 - mi
    def go(g):
        fc = (f"[0:a]aresample=48000,highpass=f=70,acompressor=threshold=-20dB:ratio=2.5:attack=5:release=60:makeup=2,"
              f"pan=stereo|c0=c0|c1=c0,volume=2dB,apad=whole_dur={vd},asplit=2[v][sc];"
              f"[1:a]aresample=48000,volume={mg}dB,volume='if(gt(t,{end}),1.6,1)':eval=frame[m];"
              f"[m][sc]sidechaincompress=threshold=0.06:ratio=3:attack=30:release=400[md];"
              f"[2:a]aresample=48000,volume=0.55[w];"
              f"[v][md][w]amix=inputs=3:normalize=0:duration=longest,volume={g}dB,"
              f"aresample=192000,alimiter=limit=0.83:attack=1:release=40:level=false,aresample=48000[out]")
        run([FF, '-y', '-loglevel', 'error', '-i', os.path.join(WORK, 'narration.wav'), '-i', os.path.join(WORK, 'music.wav'),
             '-i', os.path.join(WORK, 'whoosh.wav'), '-filter_complex', fc, '-map', '[out]', '-ar', '48000', os.path.join(WORK, 'mix.wav')])
    go(0)
    go(-14 - loud(os.path.join(WORK, 'mix.wav')))
    print('mix loudness', loud(os.path.join(WORK, 'mix.wav')), flush=True)


def ts(x):
    h = int(x // 3600); m = int(x % 3600 // 60); s = x % 60
    return f"{h:02d}:{m:02d}:{int(s):02d},{int(round((s - int(s)) * 1000)) % 1000:03d}"


def main():
    vdir, outdir = sys.argv[1], sys.argv[2]
    os.makedirs(os.path.join(WORK, 'seg'), exist_ok=True); os.makedirs(os.path.join(WORK, 'stills'), exist_ok=True)
    os.makedirs(outdir, exist_ok=True)
    TL = build_voice(vdir)
    run([PY, os.path.join(BASE, 'render.py'), 'still'])
    workers = max(1, min(4, (os.cpu_count() or 2) - 1))
    groups = [[str(i) for i in range(len(TL)) if i % workers == w] for w in range(workers)]
    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(lambda g: run([PY, os.path.join(BASE, 'render.py'), 'seg', *g]), groups))
    run([PY, os.path.join(BASE, 'music2.py')])
    with open(os.path.join(WORK, 'concat.txt'), 'w') as f:
        for i in range(len(TL)):
            f.write(f"file '{os.path.join(WORK, 'seg', f'{i:02d}.mp4')}'\n".replace('\\', '/'))
    vo = os.path.join(WORK, 'video_only.mp4')
    run([FF, '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', os.path.join(WORK, 'concat.txt'), '-c', 'copy', vo])
    vd = float(subprocess.run([FFPROBE, '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', vo],
                              capture_output=True, text=True).stdout.strip())
    mix(vd, TL[-1]['end'])
    final = os.path.join(outdir, 'inside-everyday-ep01-gps.mp4')
    run([FF, '-y', '-loglevel', 'error', '-i', vo, '-i', os.path.join(WORK, 'mix.wav'), '-map', '0:v', '-map', '1:a',
         '-c:v', 'copy', '-c:a', 'aac', '-b:a', '256k', '-shortest', '-movflags', '+faststart', final])
    # captions
    out, n = [], 1
    for sc in TL:
        for t0, t1, s in sc['caps']:
            out.append(f"{n}\n{ts(t0)} --> {ts(t1 + 0.1)}\n{s}\n"); n += 1
    open(os.path.join(outdir, 'inside-everyday-ep01-captions.srt'), 'w', encoding='utf-8').write('\n'.join(out))
    # description with chapter times
    st = {sc['id']: sc['start'] for sc in TL}
    names = [('hook', 'How does it know?'), ('constellation', 'The GPS satellites'), ('listen', 'Your phone only listens'), ('message', 'What the satellites say'),
             ('lightspeed', 'Time becomes distance'), ('circles', 'Trilateration: circles that find you'), ('fourth', 'Why you need a fourth satellite'),
             ('precision', 'Why billionths of a second matter'), ('einstein', 'Einstein and the satellite clocks'), ('drift', '10 km of error per day'),
             ('assist', 'How your phone gets help indoors'), ('accuracy', 'How accurate is it?'), ('privacy', 'Who can see your location?'), ('recap', 'Recap in three steps')]
    ch = '\n'.join(f"{int(st[k] // 60)}:{int(st[k] % 60):02d} {v}" for k, v in names)
    d = open(os.path.join(BASE, 'description.txt'), encoding='utf-8').read()
    d = re.sub(r'CHAPTERS\n(.*?)\n\n', lambda m: 'CHAPTERS\n' + ch + '\n\n', d, flags=re.S)
    d = d.replace('Narration: AI-generated voice.', 'Narration: AI-generated voice (ElevenLabs).')
    open(os.path.join(outdir, 'description.txt'), 'w', encoding='utf-8').write(d)
    for f in ('title-and-tags.txt', 'thumbnail.png'):
        shutil.copy(os.path.join(BASE, f), os.path.join(outdir, f if f != 'thumbnail.png' else 'inside-everyday-ep01-thumbnail.png'))
    # contact sheet of stills for a visual check
    print('DONE', final, round(vd, 1), 's', flush=True)


if __name__ == '__main__':
    main()
