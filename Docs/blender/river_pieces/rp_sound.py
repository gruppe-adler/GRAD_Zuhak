"""Sounds of the water mill, from recordings the user made with ElevenLabs (2026-12-28): single knocks of the clapper cut out of two takes, and the
rumble of the stones as a loop. The sound project is that of the latrine flap (two sounds, wired like a door of the game) with other names and samples.
  python rp_sound.py        reads ~/Documents/Shashpul_river_pieces/sound_raw/{clap_a,clap_b,stone_b}.wav, writes ../sound_src; rp_write.py installs from there"""
import os, re, subprocess, wave
import numpy as np
D = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_river_pieces'); O = os.path.join(D, 'sound_src'); os.makedirs(O, exist_ok=True); R = 48000
ADDON = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'); TURN = 60 / 48      # one turn of the stone, GZ_MillRotorComponent.c
for f in os.listdir(O): os.remove(os.path.join(O, f))


def read(n): return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', os.path.join(D, 'sound_raw', n + '.wav'), '-ac', '1', '-ar', str(R), '-f', 'f32le', '-'], capture_output=True, check=True).stdout, '<f4').astype(float)      # mono: only mono sounds have a place in the world


def write(n, a):
    w = wave.open(os.path.join(O, n + '.wav'), 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(R); w.writeframes((np.clip(a, -1, 1) * 32767).astype('<i2').tobytes()); w.close()


KN = []
for n in ('clap_a', 'clap_b'):
    a = read(n); h = R // 200; e = np.array([np.abs(a[i:i + h]).max() for i in range(0, len(a) - h, h)]); i = 1; on = []
    while i < len(e):
        if e[i] > 0.1 * e.max() and e[i] > 3 * max(e[max(0, i - 4):i].min(), 1e-5): on.append(i * h); i += 40
        else: i += 1
    for q, k in enumerate(on):
        s = a[max(0, k - h):k + int(0.27 * R)].copy(); p = np.abs(s).max(); j = max(0, int(np.argmax(np.abs(s) > 0.04 * p)) - 48); s = s[j:j + int(0.24 * R)]
        if len(s) < int(0.24 * R): continue
        s[:24] *= np.linspace(0, 1, 24); m = int(0.12 * R); s[-m:] *= np.linspace(1, 0, m) ** 2; X = np.abs(np.fft.rfft(s)) ** 2; f = np.fft.rfftfreq(len(s), 1 / R); KN.append((float((X * f).sum() / X.sum()), s * 0.84 / np.abs(s).max()))
KN.sort(key=lambda q: q[0]); PICK = [KN[int(round(i))] for i in np.linspace(0, len(KN) - 1, 10)]      # from the dullest to the brightest
for i, (c, s) in enumerate(PICK): write('GZ_MillClapper_%02d' % (i + 1), s)
print(len(KN), 'knocks, taken', len(PICK), 'middle frequency', [round(c) for c, s in PICK])
a = read('stone_b'); L = int(7 * TURN * R); F = len(a) - L; assert F > R // 2; t = np.linspace(0, np.pi / 2, F); b = a[:L].copy(); b[:F] = a[:F] * np.sin(t) + a[L:L + F] * np.cos(t); b *= 10 ** (-22 / 20) / np.sqrt((b ** 2).mean())      # the end runs over into the start
b = np.tanh(b / 0.8) * 0.8; write('GZ_MillStones_LP', b); print('loop %.2f s' % (L / R), 'peak %.2f' % np.abs(b).max(), 'step at the seam %.4f, usual step %.4f' % (abs(b[0] - b[-1]), np.abs(np.diff(b)).mean()))
s = open(os.path.join(ADDON, 'Sounds/Structures/LatrineFlap/GZ_LatrineFlap.acp'), encoding='utf-8').read()


def bank(s, old, new, vol, more, files):
    i = s.index('   name "%s"\n' % old); j = s.index('   Volume ', i); k = s.index('\n   }\n', s.index('   Samples {', j)) + 5
    return s[:i] + '   name "%s"\n   version 7\n' % new + re.search(r'   tl .*\n', s[i:j]).group(0) + '   Volume %g\n%s   Samples {\n%s   }' % (vol, more, ''.join('    AudioBankSampleClass Sample {\n     Filename "@%s.wav@"\n    }\n' % f for f in files)) + s[k:]


s = bank(s, 'Open_Start', 'Clapper', -14, '   "Volume variance" 3\n   "Pitch variance" 0.8\n', ['GZ_MillClapper_%02d' % (i + 1) for i in range(len(PICK))]); s = bank(s, 'Close_Start', 'Stones', -12, '   "Loop count" 255\n   "Infinite loop" 1\n   "Random start offset" 1\n', ['GZ_MillStones_LP'])
s = s.replace('"SOUND_OPEN_START"', '"SOUND_CLACK"').replace('"SOUND_CLOSE_START"', '"SOUND_STONES"'); assert s.count('{') == s.count('}') and 'Latrine' not in s; open(os.path.join(O, 'GZ_MillClapper.acp'), 'w', newline='\n', encoding='utf-8').write(s)
