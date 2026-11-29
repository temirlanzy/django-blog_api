"""Unique slugs: my-post, my-post-2, my-post-3 ..."""

from collections.abc import Callable

from django.utils.text import slugify

SLUG_BASE_MAX_LENGTH = 270  # the model allows 280: the rest is for the "-N" suffix
DEFAULT_SLUG = "post"


def build_unique_slug(title: str, is_taken: Callable[[str], bool]) -> str:
    """Make a slug from the title. `is_taken(slug)` tells if the slug is already used."""
    base = slugify(title)[:SLUG_BASE_MAX_LENGTH].rstrip("-") or DEFAULT_SLUG
    slug = base
    suffix = 1
    while is_taken(slug):
        suffix += 1
        slug = f"{base}-{suffix}"
    return slug
