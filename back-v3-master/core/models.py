# core/models.py
from django.db import models
from django.utils.translation import gettext_lazy as _
from autoslug import AutoSlugField

class TimeStampedModel(models.Model):
    """Base model with timestamps for all entities like attractions, tours."""
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True, verbose_name=_('Updated at'))

    class Meta:
        abstract = True
        ordering = ['-created_at']

class Tag(TimeStampedModel):
    """Custom Tag model for better Persian text support"""
    name = models.CharField(
        _('Name'), 
        max_length=100, 
        unique=True,
        help_text=_('Tag name (supports Persian text)')
    )
    slug = AutoSlugField(
        _('Slug'), 
        unique=True, 
        populate_from='name', 
        db_index=True,
        help_text=_('URL-friendly version of the tag name')
    )
    description = models.TextField(
        _('Description'),
        blank=True,
        help_text=_('Optional description for the tag')
    )
    color = models.CharField(
        _('Color'),
        max_length=7,
        blank=True,
        help_text=_('Hex color code for tag display (e.g., #FF5733)')
    )
    is_active = models.BooleanField(
        _('Active'),
        default=True,
        help_text=_('Whether this tag is active and can be used')
    )

    class Meta:
        verbose_name = _('Tag')
        verbose_name_plural = _('Tags')
        ordering = ['name']
        indexes = [
            models.Index(fields=['slug']),
            models.Index(fields=['is_active']),
        ]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        # Ensure slug is created even if name is in Persian
        if not self.slug:
            self.slug = self.name
        super().save(*args, **kwargs)