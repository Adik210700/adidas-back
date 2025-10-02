from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.contrib.auth.models import AbstractUser, Group, Permission


def validate_corporate_email(value):
    if not value.endswith(settings.CORPORATE_EMAIL_DOMAIN):
        raise ValidationError(f"Регистрация возможна только с почтой {settings.CORPORATE_EMAIL_DOMAIN}")

class User(AbstractUser):
    email = models.EmailField(unique=True, validators=[validate_corporate_email])
    is_staff = models.BooleanField(default=False)
    
    # Явно указать related_name, чтобы не конфликтовало с auth.User
    groups = models.ManyToManyField(
        Group,
        related_name="custom_user_set",  # <- поменяли имя
        blank=True,
        help_text='Группы, к которым относится пользователь',
        verbose_name='groups'
    )
    user_permissions = models.ManyToManyField(
        Permission,
        related_name="custom_user_set",  # <- поменяли имя
        blank=True,
        help_text='Прямые права пользователя',
        verbose_name='user permissions'
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username", "first_name", "last_name"]

    def __str__(self):
        return self.email
