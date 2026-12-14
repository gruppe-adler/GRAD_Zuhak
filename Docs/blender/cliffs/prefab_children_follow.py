"""Gives every rock child of a prefab a Hierarchy component, so that it moves with its parent in the World Editor.

Without it the cliff under a tunnel entry, and the loose stones on a cliff, stay where they were when the root is moved.

    python -I Docs/blender/cliffs/prefab_children_follow.py <prefab.et> [...]
"""
import hashlib
import re
import sys

# a child of the root (two spaces in) made from a rock prefab, without components of its own yet
CHILD = re.compile(r'(  GenericEntity : "\{[0-9A-F]{16}\}Prefabs/Rocks/[^"]+" \{\r?\n'
                   r'   ID "([0-9A-F]{16})"(\r?\n))(?!   components)')


def follow(text):
    def add(m):
        head, child, nl = m.group(1), m.group(2), m.group(3)
        guid = hashlib.md5((child + '.hierarchy').encode()).hexdigest()[:16].upper()
        return head + nl.join(('   components {', '    Hierarchy "{%s}" {' % guid, '    }', '   }', ''))
    return CHILD.subn(add, text)


if __name__ == '__main__':
    for path in sys.argv[1:]:
        with open(path, 'rb') as f:
            text, n = follow(f.read().decode('utf-8'))
        if n:
            with open(path, 'wb') as f:
                f.write(text.encode('utf-8'))
        print(n, path)
