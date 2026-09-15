import re


def scoped_secret_path(org_slug: str, rel_path: str) -> str:
    """Строит безопасный, ограниченный тенантом путь в OpenBao (защита от path traversal)."""
    clean = rel_path.strip('/').replace('..', '')
    return f'{org_slug}/{clean}' if clean else org_slug


def safe_path_segment(name: str) -> str:
    """Приводит произвольное имя к сегменту пути (например, для будущей интеграции с внешним источником)."""
    return re.sub(r'[^a-zA-Z0-9_\-.]', '_', name.strip())[:80]
