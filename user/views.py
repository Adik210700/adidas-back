from drf_spectacular.utils import extend_schema, OpenApiResponse, OpenApiParameter
from django.conf import settings
from django.contrib.auth.models import Group
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from django.core.mail import send_mail
from rest_framework import viewsets, mixins, permissions, status
from rest_framework.filters import SearchFilter, OrderingFilter
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .permissions import require_roles
from .roles import ROLE_LABELS_RU
from user.models import User
from .serializers import (
    LoginResponseSerializer, LoginWithUserSerializer,
    RefreshResponseSerializer, RefreshWithUserSerializer,
    UserBriefSerializer, UserBriefReadSerializer,
    serialize_user, CreateUserSerializer, UpdateUserSerializer, 
    SetPasswordSerializer
)


token_generator = PasswordResetTokenGenerator()

def _is_last_admin(user: User) -> bool:
    return User.objects.filter(groups__name="admin").count() == 1

class SmallPage(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 200


@extend_schema(
    tags=["Auth"],
    description="Текущий авторизованный пользователь (JWT или сессия).",
    responses={200: UserBriefSerializer, 401: None},
)
class MeView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request): 
        return Response(serialize_user(request.user))


@extend_schema(tags=["Admin • Users"])
class UserAdminViewSet(
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    mixins.RetrieveModelMixin,
    mixins.ListModelMixin,
    viewsets.GenericViewSet
):
    queryset = User.objects.all().order_by("id")
    permission_classes = [require_roles("admin")]
    authentication_classes = [JWTAuthentication]
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ["username", "email", "first_name", "last_name"]
    ordering_fields = ["username", "email", "first_name", "last_name"]
    pagination_class = SmallPage

    def get_serializer_class(self):
        if self.action == "create":
            return CreateUserSerializer
        if self.action in ("update", "partial_update"):
            return UpdateUserSerializer
        return UserBriefReadSerializer

    def create(self, request, *args, **kwargs):
        ser = self.get_serializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = ser.save()

        # Генерация одноразового токена для активации
        token = token_generator.make_token(user)

        # Формируем ссылку для фронтенда (пользователь установит пароль)
        activation_url = f"{settings.FRONTEND_URL}/restore_password?activate={token}"

        # Отправка письма на корпоративную почту
        send_mail(
            subject="Активируйте ваш аккаунт",
            message=(
                f"Перейдите по ссылке для активации: {activation_url}\nСсылка действительна 24 часа и одноразовая."
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
        )

        return Response(serialize_user(user), status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()

        # проверка снятия роли admin с последнего админа
        incoming_role = request.data.get("role", None)
        if incoming_role is not None:
            if incoming_role != "admin" and instance.groups.filter(name="admin").exists():
                if _is_last_admin(instance):
                    return Response(
                        {"detail": "Нельзя снять роль 'admin' с последнего администратора"},
                        status=400
                    )

        ser = self.get_serializer(instance, data=request.data, partial=partial)
        ser.is_valid(raise_exception=True)
        user = ser.save()
        return Response(serialize_user(user), status=status.HTTP_200_OK)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.groups.filter(name="admin").exists() and _is_last_admin(instance):
            return Response({"detail": "Нельзя удалить последнего администратора"}, status=400)
        return super().destroy(request, *args, **kwargs)

    @extend_schema(
        description="Установка одной роли пользователю",
        request={"application/json": {"type": "object", "properties": {
            "role": {"type": "string"}
        }, "required": ["role"]}},
        responses={200: UserBriefReadSerializer},
        tags=["Admin • Users"],
    )

    @action(detail=True, methods=["put"], permission_classes=[require_roles("admin")])
    def set_role(self, request, pk=None):
        user = self.get_object()
        role = request.data.get("role", None)
        if not role:
            return Response({"detail": "role is required"}, status=400)

        if role != "admin" and user.groups.filter(name="admin").exists():
            if _is_last_admin(user):
                return Response({"detail": "Нельзя снять роль 'admin' с последнего администратора"}, status=400)

        try:
            group = Group.objects.get(name=role)
        except Group.DoesNotExist:
            return Response({"detail": f"Роль '{role}' не найдена"}, status=400)

        user.groups.set([group])  # ровно одна роль
        return Response(serialize_user(user), status=200)



# Справочник ролей
@extend_schema(
    tags=["Users"],
    description="Список доступных ролей",
    responses={200: {"type":"array","items":{"type":"object","properties":{
        "name":{"type":"string"}, "label":{"type":"string"}
    }}}}
)


class RolesListView(APIView):
    permission_classes = [require_roles("admin")]
    def get(self, request):
        out = [{"name": name, "label": ROLE_LABELS_RU.get(name, name)} for name in ROLE_LABELS_RU]
        return Response(out, status=200)



@extend_schema(
    tags=["Auth"],
    description="Логин по username/password. Возвращает access/refresh и профиль пользователя с правами.",
    responses={200: LoginResponseSerializer},
)
@method_decorator(csrf_exempt, name="dispatch")
class LoginView(TokenObtainPairView):
    serializer_class = LoginWithUserSerializer



@extend_schema(
    tags=["Auth"],
    description="Обновление access по refresh. Возвращает новый access и профиль пользователя.",
    responses={200: RefreshResponseSerializer},
)
@method_decorator(csrf_exempt, name="dispatch")
class RefreshView(TokenRefreshView):
    serializer_class = RefreshWithUserSerializer



class ActivateUserView(APIView):
    """Активация пользователя по ссылке:"""

    @extend_schema(
        tags=["Auth"],
        request=SetPasswordSerializer,
        parameters=[
            OpenApiParameter(name="token", type=str, required=True, location=OpenApiParameter.QUERY),
        ],
        responses={200: OpenApiResponse(description="Успешная активация")},
    )
    def post(self, request):
        token = request.query_params.get("token")  # <-- из query
        if not token:
            return Response({"detail": "Токен не предоставлен"}, status=status.HTTP_400_BAD_REQUEST)

        user = None
        for u in User.objects.filter(is_active=False):
            if token_generator.check_token(u, token):
                user = u
                break

        if not user:
            return Response({"detail": "Ссылка недействительна или истекла"}, status=status.HTTP_400_BAD_REQUEST)

        serializer = SetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        password = serializer.validated_data["password"]

        user.set_password(password)
        user.is_active = True
        user.save()

        return Response({
            "detail": "Аккаунт активирован, теперь вы можете войти"},
            serialize_user(user), status=status.HTTP_200_OK)

