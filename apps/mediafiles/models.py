from django.db import models

class StoredFile(models.Model):
    name = models.CharField(max_length=255, primary_key=True)
    content = models.BinaryField(editable=False)
    size = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "interndn_media_file"
