# users/signals.py
"""
Placeholder for user-related signals in tour marketplace.
E.g., post-save: Create Wagtail UserPage for new verified users,
or notify on preference updates for personalized tour recs.
"""

# Future example:
# from django.db.models.signals import post_save
# from django.dispatch import receiver
# from users.models import CustomUser
# from content.models import UserPage
#
# @receiver(post_save, sender=CustomUser)
# def create_user_page(sender, instance, created, **kwargs):
#     if created and instance.is_verified:
#         UserPage.objects.create(user=instance, title=f"{instance.username}'s Travel Profile")