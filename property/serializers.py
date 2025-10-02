from rest_framework import serializers
from .models import Property, PropertyDocument

class PropertyDocumentSerializer(serializers.ModelSerializer):
    doc_type_name = serializers.ReadOnlyField(source="doc_type.name")

    class Meta:
        model = PropertyDocument
        fields = [
            "id", "property", "doc_type", "doc_type_name",
            "name", "number", "issued_at", "file", "notes", "created_at"
        ]
        read_only_fields = ["id", "created_at"]


class PropertyDocumentPayloadSerializer(serializers.Serializer):
    doc_type = serializers.IntegerField()
    name = serializers.CharField()
    number = serializers.CharField(required=False, allow_blank=True)
    issued_at = serializers.DateField(required=False)
    notes = serializers.CharField(required=False, allow_blank=True)

class PropertySerializer(serializers.ModelSerializer):
    # read-only представление документов
    documents = PropertyDocumentSerializer(many=True, read_only=True)
    # для записи — отдельное поле (без лишних read-only), не обязательно
    documents_payload = PropertyDocumentPayloadSerializer(many=True, write_only=True, required=False)


    class Meta:
        model = Property
        fields = ["id", "title", "address", "description", "created_at", "documents", "documents_payload"]
        read_only_fields = ["id", "created_at", "documents"]

    def create(self, validated_data):
        docs = validated_data.pop("documents_payload", None)
        prop = super().create(validated_data)
        if docs:
            # ожидаем список объектов вида:
            # {"doc_type": <id>, "name": "...", "number": "...", "issued_at": "2024-01-01", "notes": "..."}
            for d in docs:
                PropertyDocument.objects.create(property=prop, **d)
        return prop

    def update(self, instance, validated_data):
        docs = validated_data.pop("documents_payload", None)
        prop = super().update(instance, validated_data)
        if docs is not None:
            # простая стратегия: не трогаем существующие; добавляем новые
            for d in docs:
                PropertyDocument.objects.create(property=prop, **d)
        return prop


class SearchResponseSerializer(serializers.Serializer):
    q = serializers.CharField()
    properties = PropertySerializer(many=True)
    documents = PropertyDocumentSerializer(many=True)


class DocumentHistoryChangeSerializer(serializers.Serializer):
    field = serializers.CharField()
    old = serializers.JSONField(allow_null=True)
    new = serializers.JSONField(allow_null=True)

class DocumentHistoryEntrySerializer(serializers.Serializer):
    id = serializers.IntegerField()
    document = serializers.IntegerField()
    version = serializers.IntegerField()
    event = serializers.ChoiceField(choices=["created", "updated", "status_changed", "file_replaced", "deleted"])
    changes = DocumentHistoryChangeSerializer(many=True)
    actor_id = serializers.IntegerField(allow_null=True)
    actor_username = serializers.CharField(allow_null=True)
    created_at = serializers.DateTimeField()
    note = serializers.CharField(required=False, allow_blank=True)

class DocumentHistoryListSerializer(serializers.Serializer):
    items = DocumentHistoryEntrySerializer(many=True)
