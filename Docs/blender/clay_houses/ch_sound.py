"""Sound set of the latrine flap: the two squeaks the user supplied, wired like the engine's Structures_Door_Wooden_Shed.acp.
  python ch_sound.py <open.wav> <close.wav> <Structures_Door_Wooden_Shed.acp unpacked from the base game>
Writes into <staging>/sound_src; ch_write.py stages it from there. Mono, because only mono sounds have a place in the world."""
import os, re, sys, wave
import numpy as np
O = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_clay_houses', 'sound_src'); os.makedirs(O, exist_ok=True)
for f, k in zip(sys.argv[1:3], ('Open', 'Close')):
    w = wave.open(f); a = np.frombuffer(w.readframes(w.getnframes()), '<i2').reshape(-1, w.getnchannels()).astype(float) / 32768; r = w.getframerate(); m = a.mean(1); s = np.abs(m) > .004; i = max(0, np.argmax(s) - int(.01 * r)); e = len(m) - np.argmax(s[::-1]) + int(.03 * r)      # silence before the first squeak off, so that sound and movement start together
    m = m[i:e]; n = int(.02 * r); m[-n:] *= np.linspace(1, 0, n); m[:96] *= np.linspace(0, 1, 96); m *= .84 / np.abs(m).max(); o = wave.open(os.path.join(O, 'GZ_LatrineFlap_%s.wav' % k), 'wb'); o.setnchannels(1); o.setsampwidth(2); o.setframerate(r); o.writeframes((m * 32767).astype('<i2').tobytes()); o.close(); print(k, 'length %.2f s' % (len(m) / r), 'rms %.1f dB' % (20 * np.log10(np.sqrt((m ** 2).mean()))))
L = open(sys.argv[3], encoding='utf-8').read().split('\n')


def block(i):                                                  # lines i.. up to the closing brace of the same depth
    d = len(L[i]) - len(L[i].lstrip()); j = i + 1
    while L[j] != ' ' * d + '}': j += 1
    return i, j + 1


def drop(kind, name):
    for i, s in enumerate(L):
        if s == '  %s {' % kind and any(x == '   name "%s"' % name for x in L[i:i + 4]): a, b = block(i); del L[a:b]; return
    raise SystemExit('not found: %s %s' % (kind, name))


for n in ('SOUND_OPEN_FINISH', 'SOUND_CLOSE_FINISH', 'SOUND_MOVEMENT'): drop('SoundClass', n)
for n in ('Shader 12', 'Shader 14', 'Shader 15'): drop('ShaderClass', n)
for n in ('Open_Finish', 'Open_Finish', 'Close Finish', 'Movement'): drop('BankLocalClass', n)
for d in ('7177', '9225', '10249'):                            # and their links into the mixer
    i = next(i for i, s in enumerate(L) if s.strip() == 'id ' + d); assert 'ConnectionClass' in L[i - 1]; del L[i - 1:i + 3]
for bank, k, vol in (('Open_Start', 'Open', -12), ('Close_Start', 'Close', -12)):
    i = next(i for i, s in enumerate(L) if s == '   name "%s"' % bank); a = next(j for j in range(i, len(L)) if L[j] == '   Samples {'); _, b = block(a); L[a:b] = ['   Samples {', '    AudioBankSampleClass Sample {', '     Filename "@%s@"' % k, '    }', '   }']; j = next(j for j in range(i, a) if L[j].startswith('   Volume ')); L[j] = '   Volume %g' % vol
t = '\n'.join(L); assert t.count('{') == t.count('}') and 'Door_Wooden' not in t; open(os.path.join(O, 'GZ_LatrineFlap.acp'), 'w', newline='\n', encoding='utf-8').write(t); print(len(L), 'lines')
