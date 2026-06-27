# users/models.py (full file with overrides)
from django.contrib.auth.models import AbstractUser, Group, Permission
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from phonenumber_field.modelfields import PhoneNumberField
from core.models import TimeStampedModel
import random
from datetime import timedelta

class CustomUser(AbstractUser, TimeStampedModel):
    """Custom user for tour marketplace: Phone-based auth, SMS OTP verify, prefs for tours."""
    phone_number = PhoneNumberField(
        unique=True, 
        verbose_name=_("Phone for SMS & login")
    )
    is_verified = models.BooleanField(default=False, help_text=_("SMS verification status"))
    otp_code = models.CharField(max_length=6, blank=True, null=True, help_text=_("Temp OTP for SMS verify"))
    otp_expiry = models.DateTimeField(blank=True, null=True, help_text=_("OTP expiry time"))

    # Optional fields
    email = models.EmailField(blank=True, null=True)
    bio = models.TextField(blank=True, max_length=500)
    profile_image = models.ImageField(upload_to='profiles/', blank=True, null=True)
    preferences = models.JSONField(default=dict, blank=True)  # e.g., {'beach': true}

    # Override M2M to fix reverse accessor clashes (unique related_name)
    groups = models.ManyToManyField(
        Group,
        verbose_name=_('groups'),
        blank=True,
        help_text=_('The groups this user belongs to.'),
        related_name='custom_user_set',  # Unique namespace
        related_query_name='custom_user',
    )
    user_permissions = models.ManyToManyField(
        Permission,
        verbose_name=_('user permissions'),
        blank=True,
        help_text=_('Specific permissions for this user.'),
        related_name='custom_user_set',  # Unique namespace
        related_query_name='custom_user',
    )

    USERNAME_FIELD = 'phone_number'  # Login with phone
    REQUIRED_FIELDS = ['username']  # Optional username

    class Meta:
        verbose_name = _('User')
        verbose_name_plural = _('Users')

    def clean(self):
        super().clean()
        if self.otp_expiry and self.otp_expiry < timezone.now():
            self.otp_code = None
            self.otp_expiry = None

    def generate_otp(self):
        """Generate 6-digit OTP, set 2-minute expiry."""
        self.otp_code = str(random.randint(100000, 999999))
        self.otp_expiry = timezone.now() + timedelta(minutes=2)
        self.save(update_fields=['otp_code', 'otp_expiry'])

    def verify_otp(self, otp: str) -> bool:
        """Check OTP validity; clear on success."""
        if (self.otp_code == otp and
            self.otp_expiry and self.otp_expiry > timezone.now()):
            self.is_verified = True
            self.otp_code = None
            self.otp_expiry = None
            self.save(update_fields=['is_verified', 'otp_code', 'otp_expiry'])
            return True
        return False

    def __str__(self):
        return str(self.phone_number)