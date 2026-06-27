# core/services.py
from .models import TaggedItem
from .utils import generate_slug


def tag_create(name: str, **kwargs):
    """Create or retrieve a tag, auto-generating its slug.

    Effect: Ensures tags (e.g., 'beach' for attractions) are unique and slugged for filtering
    tours/packages in your marketplace. Uses get_or_create to avoid duplicates; updates slug if new.

    Args:
        name (str): Tag name (e.g., 'adventure').
        **kwargs: Additional fields for TaggedItem (e.g., description='Outdoor fun').

    Returns:
        TaggedItem: The created or existing tag instance.
    """
    tag, created = TaggedItem.objects.get_or_create(name=name.strip(), defaults=kwargs)
    if created:
        tag.slug = generate_slug(name)
        tag.save()
    return tag