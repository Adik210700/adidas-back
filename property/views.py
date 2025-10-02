import mimetypes
from django.db.models import Q
from django.http import Http404, FileResponse
from django.shortcuts import get_object_or_404
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import viewsets, permissions
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.decorators import action
from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiTypes, OpenApiExample
from simple_history.utils import get_history_model_for_model

from user.permissions import require_roles
from .serializers import (
    PropertySerializer, PropertyDocumentSerializer, 
    SearchResponseSerializer, DocumentHistoryListSerializer
)
from .models import Property, PropertyDocument



class SearchView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        parameters=[
            OpenApiParameter("q", OpenApiTypes.STR, OpenApiParameter.QUERY, description="Поисковая строка"),
        ],
        responses=SearchResponseSerializer,
        tags=["Search"],
    )
    def get(self, request):
        q = request.query_params.get("q", "").strip()

        props_qs = Property.objects.none()
        docs_qs = PropertyDocument.objects.select_related("property", "doc_type").none()

        if q:
            props_qs = Property.objects.filter(
                Q(title__icontains=q) |
                Q(address__icontains=q) |
                Q(description__icontains=q)
            )[:20]

            docs_qs = PropertyDocument.objects.select_related("property", "doc_type").filter(
                Q(name__icontains=q) |
                Q(number__icontains=q) |
                Q(notes__icontains=q) |
                Q(property__title__icontains=q)
            )[:20]

        return Response({
            "q": q,
            "properties": PropertySerializer(props_qs, many=True).data,
            "documents": PropertyDocumentSerializer(docs_qs, many=True).data,
        })


class PropertyViewSet(viewsets.ModelViewSet):
    queryset = Property.objects.all()
    serializer_class = PropertySerializer
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        description="История изменений объекта недвижимости",
        parameters=[
            OpenApiParameter("limit", OpenApiTypes.INT, OpenApiParameter.QUERY, required=False,
                             description="Сколько записей (по умолчанию 50)"),
            OpenApiParameter("offset", OpenApiTypes.INT, OpenApiParameter.QUERY, required=False,
                             description="Смещение"),
        ],
        responses={200: DocumentHistoryListSerializer},  # структура совпадает
        tags=["Property"],
    )
    @action(detail=True, methods=["get"])
    def history(self, request, pk=None):
        try:
            limit = int(request.query_params.get("limit", 50))
            offset = int(request.query_params.get("offset", 0))
        except ValueError:
            return Response({"detail": "limit/offset must be ints"}, status=400)

        hist_qs = Property.history.filter(id=pk).order_by("-history_date", "-history_id")
        total = hist_qs.count()
        records = list(hist_qs[offset: offset + limit])

        FIELDS = ["title", "address", "description"]
        items = []
        for idx, rec in enumerate(records):
            prev = None
            if offset + idx + 1 < total:
                prev = hist_qs[offset + idx + 1]

            changes = []
            if rec.history_type == "+":
                for f in FIELDS:
                    val = getattr(rec, f)
                    if val not in (None, "", []):
                        changes.append({"field": f, "old": None, "new": val})
                event = "created"
            elif rec.history_type == "-":
                for f in FIELDS:
                    val = getattr(rec, f)
                    if val not in (None, "", []):
                        changes.append({"field": f, "old": val, "new": None})
                event = "deleted"
            else:
                event = "updated"
                if prev is not None:
                    for f in FIELDS:
                        old = getattr(prev, f)
                        new = getattr(rec, f)
                        if str(old) != str(new):
                            changes.append({"field": f, "old": old, "new": new})

            actor = rec.history_user
            items.append({
                "id": rec.history_id,
                "document": int(pk),  # поле имени не критично, фронту без разницы — он показывает
                "version": total - (offset + idx),
                "event": event,
                "changes": changes,
                "actor_id": actor.id if actor else None,
                "actor_username": getattr(actor, "username", None),
                "created_at": rec.history_date,
                "note": rec.history_change_reason or ""
            })

        return Response({"items": items})

    # Чтобы писать причину в историю при PUT/PATCH/DELETE:
    def perform_update(self, serializer):
        serializer.instance._change_reason = (
            self.request.data.get("change_reason") or "update property"
        )
        serializer.save()

    def perform_destroy(self, instance):
        instance._change_reason = "delete property"
        super().perform_destroy(instance)



class PropertyDocumentViewSet(viewsets.ModelViewSet):
    queryset = PropertyDocument.objects.select_related("property", "doc_type").all()
    serializer_class = PropertyDocumentSerializer
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]  # для загрузки/замены файлов

    def _download_file(self, file_field, filename, content_type=None):
        if not file_field:
            raise Http404("File not found")
        file_obj = file_field.open("rb")
        response = FileResponse(file_obj, as_attachment=True, filename=filename)
        if content_type:
            response["Content-Type"] = content_type
        return response
    

    @extend_schema(
        description="Скачать PDF-версию документа",
        responses={200: None},  # FileResponse
        tags=["PropertyDocument"],
    )
    @action(
        detail=True, methods=["get"],
        permission_classes=[require_roles("admin", "manager", "user")]
    )
    def download_pdf(self, request, pk=None):
        doc = get_object_or_404(PropertyDocument, pk=pk)
        return self._download_file(doc.file, "document.pdf", "application/pdf")


    @extend_schema(
        description="Скачать оригинальный файл документа",
        responses={200: None},  # FileResponse
        tags=["PropertyDocument"],
    )
    @action(
        detail=True, methods=["get"],
        permission_classes=[require_roles("admin", "manager")]
    )
    def download_original(self, request, pk=None):
        doc = get_object_or_404(PropertyDocument, pk=pk)
        ctype, _ = mimetypes.guess_type(doc.file.name)
        return self._download_file(doc.file, doc.file.name, ctype)


    @extend_schema(
        description="Заменить файл документа",
        request={
            "multipart/form-data": {
                "type": "object",
                "properties": {"file": {"type": "string", "format": "binary"}},
                "required": ["file"],
            }
        },
        responses={200: PropertyDocumentSerializer},
        tags=["PropertyDocument"],
    )
    @action(
        detail=True, methods=["post"],
        permission_classes=[require_roles("admin")]
    )
    def replace_file(self, request, pk=None):
        doc = get_object_or_404(PropertyDocument, pk=pk)
        new_file = request.FILES.get("file")
        if not new_file:
            return Response({"detail": "file is required"}, status=400)
        doc.file = new_file
        doc._change_reason = "replace file"  # ← ВАЖНО: до save()
        doc.save(update_fields=["file"])
        return Response(self.get_serializer(doc).data)

    def _get_changes_on_create(self, record, fields):
        changes = []
        for f in fields:
            val = getattr(record, f)
            if val not in (None, "", []):
                changes.append({"field": f.rstrip("_id").replace("_", " "), "old": None, "new": val})
        return changes

    def _get_changes_on_delete(self, record, fields):
        changes = []
        for f in fields:
            val = getattr(record, f)
            if val not in (None, "", []):
                changes.append({"field": f.rstrip("_id").replace("_", " "), "old": val, "new": None})
        return changes

    def _get_changes_on_update(self, prev, record, fields):
        changes = []
        for f in fields:
            old = getattr(prev, f)
            new = getattr(record, f)
            if str(old) != str(new):
                changes.append({
                    "field": f.rstrip("_id").replace("_", " "),
                    "old": old, "new": new
                })
        return changes


    @extend_schema(
        description="История версий/изменений документа",
        parameters=[
            OpenApiParameter("limit", OpenApiTypes.INT, OpenApiParameter.QUERY, required=False,
                             description="Сколько записей вернуть (по умолчанию 50)"),
            OpenApiParameter("offset", OpenApiTypes.INT, OpenApiParameter.QUERY, required=False,
                             description="Смещение для пагинации"),
        ],
        responses={200: DocumentHistoryListSerializer},
        tags=["PropertyDocument"],
        examples=[
            OpenApiExample(
                "Пример ответа",
                value={
                    "items": [
                        {
                            "id": 12,
                            "document": 5,
                            "version": 3,
                            "event": "file_replaced",
                            "changes": [
                                {"field": "file", "old": "docs/old.pdf", "new": "docs/new.pdf"}
                            ],
                            "actor_id": 2,
                            "actor_username": "admin",
                            "created_at": "2025-08-24T15:12:03Z",
                            "note": "замена повреждённого файла"
                        },
                        {
                            "id": 11,
                            "document": 5,
                            "version": 2,
                            "event": "status_changed",
                            "changes": [
                                {"field": "status", "old": "active", "new": "archived"}
                            ],
                            "actor_id": 3,
                            "actor_username": "manager1",
                            "created_at": "2025-08-20T09:44:10Z"
                        }
                    ]
                }
            )
        ],
    )
    @action(
        detail=True, methods=["get"],
        permission_classes=[require_roles("admin", "manager")]
    )
    def history(self, request, pk=None):
        # пагинация
        try:
            limit = int(request.query_params.get("limit", 50))
            offset = int(request.query_params.get("offset", 0))
        except ValueError:
            return Response({"detail": "limit/offset must be ints"}, status=400)

        hist_qs = self.get_queryset().model.history.filter(id=pk).order_by("-history_date", "-history_id")
        total = hist_qs.count()
        records = list(hist_qs[offset: offset + limit])

        items = []

        # для сравнения нам нужно "следующее" (предыдущее по времени) состояние
        def get_field(rec, name):
            return getattr(rec, name)

        FIELDS = ["doc_type_id", "name", "number", "issued_at", "file", "notes", "status"]

        for idx, rec in enumerate(records):
            prev = None
            if offset + idx + 1 < total:
                prev = hist_qs[offset + idx + 1]

            # вычислим изменения
            if rec.history_type == "+":
                changes = self._get_changes_on_create(rec, FIELDS)
                event = "created"
            elif rec.history_type == "-":
                changes = self._get_changes_on_delete(rec, FIELDS)
                event = "deleted"
            else:
                changes = self._get_changes_on_update(prev, rec, FIELDS) if prev else []
                if any(c["field"] == "status" for c in changes):
                    event = "status_changed"
                elif any(c["field"] == "file" for c in changes):
                    event = "file_replaced"
                else:
                    event = "updated"


            actor = rec.history_user
            version = total - (offset + idx)
            items.append({
                "id": rec.history_id,
                "document": int(pk),
                "version": version,
                "event": event,
                "changes": changes,
                "actor_id": actor.id if actor else None,
                "actor_username": getattr(actor, "username", None),
                "created_at": rec.history_date,
                "note": rec.history_change_reason or ""
            })

        return Response({"items": items})

    @extend_schema(
        description="Изменить статус документа",
        request={"application/json": {"type": "object", "properties": {"status": {"type": "string"}},
                                      "required": ["status"]}},
        responses={200: PropertyDocumentSerializer},
        tags=["PropertyDocument"],
    )
    @action(
        detail=True, methods=["post"],
        permission_classes=[require_roles("admin", "manager")]
    )
    def set_status(self, request, pk=None):
        doc = get_object_or_404(PropertyDocument, pk=pk)
        status_val = request.data.get("status")
        if not status_val:
            return Response({"detail": "status is required"}, status=400)
        doc.status = status_val
        doc._change_reason = f"status -> {status_val}"  # ← до save()
        doc.save(update_fields=["status"])
        return Response(self.get_serializer(doc).data)

