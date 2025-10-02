from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from rest_framework.routers import DefaultRouter

from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularSwaggerView,
    SpectacularRedocView,
)

from user.views import (
    UserAdminViewSet, 
    LoginView,
    RefreshView,
    MeView,
    RolesListView,
    ActivateUserView
)
from doc_types.views import DocTypeViewSet
from property.views import (
    SearchView,
    PropertyViewSet,
    PropertyDocumentViewSet
)


router = DefaultRouter()
router.register(r'api/doc-types', DocTypeViewSet, basename="doc-type")
router.register(r"api/properties", PropertyViewSet, basename="property")
router.register(r"api/property-documents", PropertyDocumentViewSet, basename="property-document")
router.register(r"api/admin/users", UserAdminViewSet, basename="admin-users")

urlpatterns = [
    path('admin/', admin.site.urls),
    path("", include(router.urls)),

    path("api/auth/login/",   LoginView.as_view(), name="token-obtain-pair"),
    path("api/auth/refresh/", RefreshView.as_view(), name="token-refresh"),
    path("api/auth/me/",      MeView.as_view(), name="me"),
    path("api/auth/restore_password/", ActivateUserView.as_view(), name="activate-user"),

    path('api/roles/',        RolesListView.as_view(), name="roles"),
    path("api/search/",       SearchView.as_view(), name="search"),

    # OpenAPI схема и UI
    path("api/schema/",         SpectacularAPIView.as_view(), name="schema"),
    path("api/schema/swagger/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/schema/redoc/",   SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)