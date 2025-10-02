from rest_framework import viewsets
from .models import DocType
from .serializers import DocTypeSerializer

class DocTypeViewSet(viewsets.ModelViewSet):
    queryset = DocType.objects.all()
    serializer_class = DocTypeSerializer
