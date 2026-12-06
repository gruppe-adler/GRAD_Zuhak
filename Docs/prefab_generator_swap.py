"""Swaps the vanilla bushline / treeline prefab generators in the world layers for the GZ_PG_* copies (Prefabs/Generators/Bushline).
Only the header line of each generator entity changes (class and prefab); seeds, instance settings and the generated plants stay,
so nothing regenerates until you touch a shape.
  python -I Docs/prefab_generator_swap.py            dry run: counts per prefab
  python -I Docs/prefab_generator_swap.py --apply    writes the layers (CLOSE THE WORLD; the .layer files are saved next to
                                                     themselves as .layer.pgbak)
Power line generators are not touched."""
import glob, os, re, shutil, sys

ADDON = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
COPIES = os.path.join(ADDON, 'Prefabs', 'Generators', 'Bushline')
LAYERS = os.path.join(ADDON, 'worlds', 'gradzuhak_Layers')
APPLY = '--apply' in sys.argv

copies = {}
for meta in glob.glob(os.path.join(COPIES, 'GZ_PG_*.et.meta')):
    m = re.search(r'Name "(\{[0-9A-F]+\}Prefabs/Generators/Bushline/GZ_(PG_[A-Za-z0-9_]+\.et))"', open(meta, encoding='utf-8').read())
    if m:
        copies[m.group(2)] = m.group(1)

head = re.compile(r'^(\s*)(\$grp )?PrefabGeneratorEntity : "\{[0-9A-F]+\}[^"]*?/(PG_[A-Za-z0-9_]+\.et)"', re.M)
total = {}
for path in sorted(glob.glob(os.path.join(LAYERS, '*.layer'))):
    text = open(path, encoding='utf-8').read()

    def swap(m):
        name = m.group(3)
        if name not in copies:
            return m.group(0)
        total[name] = total.get(name, 0) + 1
        return '%s%sGZ_PrefabGeneratorEntity : "%s"' % (m.group(1), m.group(2) or '', copies[name])
    new = head.sub(swap, text)
    if new != text and APPLY:
        shutil.copyfile(path, path + '.pgbak')
        open(path, 'w', encoding='utf-8', newline='').write(new)
        print('written', os.path.basename(path))
for k, v in sorted(total.items()):
    print('%4d  %s' % (v, k))
print(sum(total.values()), 'generators', 'swapped' if APPLY else 'would be swapped (dry run)')
