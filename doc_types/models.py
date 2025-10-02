from django.db import models

class DocType(models.Model):
    name = models.CharField(max_length=55)
    description = models.TextField(blank=True, null=True)

    def __str__(self):
        return self.name
