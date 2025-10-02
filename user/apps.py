from django.apps import AppConfig
from django.db.models.signals import post_migrate


def _ensure_roles(sender, **kwargs):
    from django.contrib.auth.models import Group
    for name in ("user", "manager", "admin"):
        Group.objects.get_or_create(name=name)

def _ensure_default_roles_for_users(sender, **kwargs):
    # опционально: выдаём роль всем без роли
    from .models import User
    from django.contrib.auth.models import Group
    g_user, _ = Group.objects.get_or_create(name="user")
    g_manager, _ = Group.objects.get_or_create(name="manager")
    g_admin, _ = Group.objects.get_or_create(name="admin")
    for u in User.objects.all():
        if u.groups.exists():
            continue
        if u.is_superuser:
            u.groups.add(g_admin)
        elif u.is_staff:
            u.groups.add(g_manager)
        else:
            u.groups.add(g_user)

def ensure_first_superuser(sender, **kwargs):
    import os, logging
    from django.conf import settings
    from django.contrib.auth import get_user_model
    from django.contrib.auth.models import Group
    from django.utils.crypto import get_random_string

    log = logging.getLogger(__name__)
    User = get_user_model()

    # Если в БД уже есть хоть один пользователь — ничего не делаем
    if User.objects.exists():
        return

    username = os.getenv("DJANGO_SUPERUSER_USERNAME") or os.getenv("ADMIN_USERNAME") or "admin"
    domain   = os.getenv("CORPORATE_EMAIL_DOMAIN") or "example.com"
    email    = os.getenv("DJANGO_SUPERUSER_EMAIL") or os.getenv("ADMIN_EMAIL") or f"admin@{domain}"

    # генерим пароль, если не передан через env
    password = os.getenv("DJANGO_SUPERUSER_PASSWORD") or os.getenv("ADMIN_PASSWORD") or get_random_string(12)

    # создаём суперюзера
    u = User.objects.create_superuser(username=username, email=email, password=password)
    # на всякий: staff=true
    if not u.is_staff:
        u.is_staff = True
        u.save(update_fields=["is_staff"])

    # добавим роль 'admin' (группа)
    try:
        g, _ = Group.objects.get_or_create(name="admin")
        u.groups.add(g)
    except Exception:
        pass

    if settings.DEBUG:
        log.warning("Создан первый суперпользователь: %s / %s (email: %s)", username, password, email)
    else:
        log.warning("Создан первый суперпользователь: %s (пароль задан через ENV или сгенерирован)", username)


class AuthConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "user"

    def ready(self):
        post_migrate.connect(_ensure_roles, sender=self)
        post_migrate.connect(_ensure_default_roles_for_users, sender=self)  # убери, если не нужно авто-назначение
        post_migrate.connect(ensure_first_superuser, sender=self)
