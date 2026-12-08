from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def role_required(*roles):
    """Require an active authenticated user with one of the explicitly allowed roles."""
    def decorator(view):
        @login_required
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if not request.user.is_active or request.user.effective_role not in roles:
                raise PermissionDenied("Your account does not have access to this page.")
            return view(request, *args, **kwargs)
        return wrapped
    return decorator
