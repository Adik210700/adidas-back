from django.db import models
from doc_types.models import DocType
from simple_history.models import HistoricalRecords

class Property(models.Model):
    title = models.CharField(max_length=200)               # например: "Квартира на Абая, 12"
    address = models.CharField(max_length=255, blank=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    history = HistoricalRecords()

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class PropertyDocument(models.Model):
    property = models.ForeignKey("property.Property", on_delete=models.CASCADE, related_name="documents")
    doc_type = models.ForeignKey(DocType, on_delete=models.PROTECT, related_name="documents")
    name = models.CharField(max_length=200)
    number = models.CharField(max_length=100, blank=True)
    issued_at = models.DateField(blank=True, null=True)
    file = models.FileField(upload_to="documents/", blank=True, null=True)
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=50, default="active")
    created_at = models.DateTimeField(auto_now_add=True)

    history = HistoricalRecords()

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.doc_type.name})"
