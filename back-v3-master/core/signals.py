# core/signals.py
from django.db.models.signals import post_save
from django.dispatch import receiver
from .utils import generate_blurhash

# Temporarily comment out until attractions app is created (Phase 4)
# @receiver(post_save, sender='attractions.TouristSite')
# def generate_image_blurhash(sender, instance, created, **kwargs):
#     """Auto-generate blurhash on image save for fast previews.
#
#     Effect: Triggers post-save to compute and store blurhash in instance.blurhash,
#     enhancing UX for lazy-loaded attraction images without manual intervention.
#     """
#     if created and instance.image:  # Assuming TouristSite has image field
#         blurhash_str = generate_blurhash(instance.image.path)
#         if blurhash_str:
#             instance.blurhash = blurhash_str
#             instance.save(update_fields=['blurhash'])

# Alternative: Generic signal for any image model (connect in app-specific ready())
# For now, this is a placeholder—test manually in shell as per last response