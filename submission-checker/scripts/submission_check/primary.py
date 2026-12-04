"""Select a main artifact without banning additional delivered artifacts."""
from pathlib import Path


class AmbiguousPrimary(ValueError):
    pass


def select_primary(paths, stem):
    paths = sorted(map(Path, paths))
    preferred = [p for p in paths if p.stem == stem]
    if len(preferred) == 1:
        return preferred[0]
    if len(paths) == 1:
        return paths[0]
    return None


def select_build_primary(root, paths, stem):
    """Canonical build locations take precedence, including invalid placeholders.

    Return the selected path before validating it: a broken primary must never
    be replaced by a valid additional artifact.
    """
    root = Path(root)
    if stem:
        for relative in (Path('source/blender') / (stem + '.blend'), Path(stem + '.blend')):
            candidate = root / relative
            if candidate.exists() or candidate.is_symlink():
                return candidate
    return select_primary(paths, stem)
