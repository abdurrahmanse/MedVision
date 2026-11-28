import os

# apps/api/app/core/paths.py -> repository root (resolves to "/" inside the container)
_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../.."))


def resolve_path(path: str) -> str:
    """Resolve a configured path whether the API runs from the repo root or apps/api."""
    if os.path.isabs(path) or os.path.exists(path):
        return os.path.abspath(path)
    return os.path.abspath(os.path.join(_REPO_ROOT, path))
