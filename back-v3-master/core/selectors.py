# core/selectors.py
from .models import TaggedItem


def tag_list(used_only: bool = False):
    """Retrieve a list of tags, optionally filtered to used ones.

    Effect: Fetches tags for UI dropdowns or filters (e.g., show popular tags like 'budget' for
    hotel searches). No side effects; returns lightweight dicts for fast serialization in APIs.
    'used_only' stubbed for future annotation (e.g., count usages in attractions).

    Args:
        used_only (bool, optional): If True, filter tags with related content. Defaults to False.

    Returns:
        list[dict]: List of {'id': int, 'name': str, 'slug': str}.
    """
    queryset = TaggedItem.objects.all()
    if used_only:
        # Assuming TaggedItem usage via taggit; filter if has related content
        pass  # Stub: queryset = queryset.annotate(num_times=Count('taggit_taggeditem_items'))
    return list(queryset.values('id', 'name', 'slug'))