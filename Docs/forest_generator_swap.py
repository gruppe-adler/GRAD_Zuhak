"""Swaps the vanilla forest generators in the world layers for the GZ_FG_* copies (Prefabs/Generators/Forest).
Only the header line of each generator entity changes (class and prefab); seeds, flags set on the instance and the generated trees
stay, so nothing regenerates until you touch a shape.
  python -I Docs/forest_generator_swap.py            dry run: counts per prefab
  python -I Docs/forest_generator_swap.py --apply    writes the layers (CLOSE THE WORKBENCH, or reload the world afterwards;
                                                     the .layer files are backed up next to themselves as .layer.fgbak)
Prefabs without a copy (FG_Kunar_Forest is not in the game files) stay as they are."""
import glob, os, re, shutil, sys

ADDON = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
FOREST = os.path.join(ADDON, 'Prefabs', 'Generators', 'Forest')
LAYERS = os.path.join(ADDON, 'worlds', 'gradzuhak_Layers')
APPLY = '--apply' in sys.argv

# vanilla file name -> (GZ resource name with GUID)
copies = {}
for meta in glob.glob(os.path.join(FOREST, 'GZ_FG_*.et.meta')):
    m = re.search(r'Name "(\{[0-9A-F]+\}Prefabs/Generators/Forest/GZ_(FG_[A-Za-z0-9_]+\.et))"', open(meta, encoding='utf-8').read())
    if m:
        copies[m.group(2)] = m.group(1)

head = re.compile(r'^(\s*)(\$grp )?ForestGeneratorEntity : "\{[0-9A-F]+\}[^"]*?/(FG_[A-Za-z0-9_]+\.et)"', re.M)
total = {}
for path in sorted(glob.glob(os.path.join(LAYERS, '*.layer'))):
    text = open(path, encoding='utf-8').read()

    def swap(m):
        name = m.group(3)
        if name not in copies:
            return m.group(0)
        total[name] = total.get(name, 0) + 1
        return '%s%sGZ_ForestGeneratorEntity : "%s"' % (m.group(1), m.group(2) or '', copies[name])
    new = head.sub(swap, text)
    if new != text and APPLY:
        shutil.copyfile(path, path + '.fgbak')
        open(path, 'w', encoding='utf-8', newline='').write(new)
        print('written', os.path.basename(path))
for k, v in sorted(total.items()):
    print('%4d  %s' % (v, k))
print(sum(total.values()), 'generators', 'swapped' if APPLY else 'would be swapped (dry run)')
