# users/selectors.py
from django.contrib.auth import get_user_model

User = get_user_model()

def user_by_id(user_id: int):
    """Fetch user by ID."""
    try:
        return User.objects.get(id=user_id)
    except User.DoesNotExist:
        return None

def user_profile(user_id: int):
    """Get profile with phone/prefs for tour personalization."""
    return user_by_id(user_id)