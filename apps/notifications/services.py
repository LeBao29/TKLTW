from .models import Notification


def create_notification(recipient, type, title, body, target_url=None):
    """Persist an in-app notification; caller controls transaction and authorization."""
    notification = Notification(recipient=recipient, type=type, title=title, body=body, target_url=target_url or '')
    notification.full_clean()
    notification.save()
    return notification
