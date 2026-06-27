# content/models.py
from django.db import models
from core.models import TimeStampedModel
from users.models import CustomUser

class UserProfile(TimeStampedModel):
    """User profile for tour marketplace."""
    user = models.OneToOneField(
        CustomUser, 
        on_delete=models.CASCADE,
        related_name='profile'
    )
    travel_bio = models.TextField(blank=True, help_text="User's travel biography")
    profile_image = models.ImageField(upload_to='profiles/', blank=True, null=True)
    
    class Meta:
        verbose_name = "User Profile"
        verbose_name_plural = "User Profiles"
    
    def __str__(self):
        return f"Profile for {self.user.email}"