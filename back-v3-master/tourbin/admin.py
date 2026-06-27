# tourbin/admin.py
"""
Admin configuration for token blacklist models.
This ensures OutstandingToken and BlacklistedToken are visible in the admin panel.

The token_blacklist app automatically registers these models when installed,
but we import the admin module here to ensure it's loaded.
"""
# Import token blacklist admin to ensure models are registered
try:
    from rest_framework_simplejwt.token_blacklist import admin as token_blacklist_admin
    # The admin module will automatically register OutstandingToken and BlacklistedToken
except ImportError:
    # Token blacklist app not installed
    pass

