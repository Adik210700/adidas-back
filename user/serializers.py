from __future__ import annotations
from django.conf import settings
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer, TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from user.models import User


class CreateUserSerializer(serializers.ModelSerializer):
    role = serializers.CharField(required=True)

    class Meta:
        model = User
        fields = ["email", "first_name", "last_name", "username", "role"]

    def validate_email(self, email):
        domain = getattr(settings, "CORPORATE_EMAIL_DOMAIN", None)
        if not email.endswith(domain):
            raise serializers.ValidationError(f"Используйте корпоративную почту *{domain}")
        return email

    def validate_role(self, role):
        if not Group.objects.filter(name=role).exists():
            raise serializers.ValidationError(f"Роль '{role}' не найдена")
        return role

    def create(self, validated_data):
        role = validated_data.pop("role")
        user = User.objects.create(**validated_data, is_active=False)
        user.groups.set([Group.objects.get(name=role)])
        return user

def serialize_user(u: User) -> dict:
    role = u.groups.values_list("name", flat=True).first()
    return {
        "id": u.id,
        "username": u.username,
        "first_name": u.first_name,
        "last_name": u.last_name,
        "email": u.email,
        "role": role,
    }

class UpdateUserSerializer(serializers.Serializer):
    email = serializers.EmailField(required=False)
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    last_name  = serializers.CharField(max_length=150, required=False, allow_blank=True)
    password   = serializers.CharField(write_only=True, required=False, min_length=8)
    username   = serializers.CharField(max_length=150, required=False, allow_blank=True)
    is_staff   = serializers.BooleanField(required=False)
    role = serializers.CharField(required=False)

    def validate_email(self, email):
        qs = User.objects.filter(email__iexact=email)
        if self.instance: qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Пользователь с таким email уже существует")
        return email

    def validate_role(self, role):
        if role and not Group.objects.filter(name=role).exists():
            raise serializers.ValidationError(f"Роль '{role}' не найдена")
        return role

    def update(self, instance, data):
        role = data.pop("role", None)
        new_pw = data.pop("password", None)
        username = data.pop("username", None)

        for key, val in data.items():
            setattr(instance, key, val)

        if username is not None and username.strip() != instance.username:
            new_u = username.strip()
            if User.objects.filter(username__iexact=new_u).exclude(pk=instance.pk).exists():
                raise serializers.ValidationError({"username": "Такой username уже занят"})
            instance.username = new_u

        if new_pw:
            validate_password(new_pw, user=instance)
            instance.set_password(new_pw)

        instance.save()

        if role is not None:
            instance.groups.set([Group.objects.get(name=role)])

        return instance


class UserBriefSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    username = serializers.CharField()
    first_name = serializers.CharField(allow_blank=True)
    last_name = serializers.CharField(allow_blank=True)
    email = serializers.EmailField(allow_blank=True)
    is_staff = serializers.BooleanField()
    is_superuser = serializers.BooleanField()
    role = serializers.CharField()


class UserBriefReadSerializer(serializers.ModelSerializer):
    role = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ("id", "username", "first_name", "last_name",
                  "email", "role")

    def get_role(self, obj):
        return obj.groups.values_list("name", flat=True).first()    


class LoginResponseSerializer(serializers.Serializer):
    access = serializers.CharField()
    refresh = serializers.CharField()
    user = UserBriefSerializer()


class RefreshResponseSerializer(serializers.Serializer):
    access = serializers.CharField()
    user = UserBriefSerializer()


# ---- Реальные сериализаторы ----
class LoginWithUserSerializer(TokenObtainPairSerializer):
    """Логин: access/refresh + профиль пользователя с правами."""
    def validate(self, attrs):
        data = super().validate(attrs)
        data["user"] = serialize_user(self.user)
        return data


class RefreshWithUserSerializer(TokenRefreshSerializer):
    """Refresh: новый access + профиль пользователя."""
    def validate(self, attrs):
        data = super().validate(attrs)
        refresh = RefreshToken(attrs["refresh"])
        uid = refresh.get("user_id")
        if uid:
            u = User.objects.get(pk=uid)
            data["user"] = serialize_user(u)
        return data


class SetPasswordSerializer(serializers.Serializer):
    password = serializers.CharField(write_only=True, min_length=8)
    
    def validate_password(self, value):
        validate_password(value)
        return value
    

# ---- Схемы для Swagger ----
class PermissionRuItemSerializer(serializers.Serializer):
    code = serializers.CharField()
    label = serializers.CharField()