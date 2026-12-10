"""Safe image ingestion: content sniffing, size/pixel limits, re-encode to WebP (drops EXIF/metadata), random names."""
import io
import uuid

from django.conf import settings
from django.core.files.base import ContentFile
from PIL import Image, ImageOps, UnidentifiedImageError
from rest_framework import serializers

ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}


def process_image(upload, *, max_side: int = 2000) -> ContentFile:
    limits = settings.UPLOAD_LIMITS
    if upload.size > limits["image_max_bytes"]:
        raise serializers.ValidationError("La imagen pesa más de 5 MB.")
    try:
        upload.seek(0)
        probe = Image.open(upload)
        fmt = probe.format
        probe.verify()  # structural check
        upload.seek(0)
        img = Image.open(upload)
        if img.width * img.height > limits["image_max_pixels"]:
            raise serializers.ValidationError("Las dimensiones de la imagen son demasiado grandes.")
        img.load()
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError):
        raise serializers.ValidationError("Sube una imagen JPEG, PNG o WebP válida.") from None
    if fmt not in ALLOWED_FORMATS:
        raise serializers.ValidationError("Sube una imagen JPEG, PNG o WebP válida.")
    img = ImageOps.exif_transpose(img)
    img = img.convert("RGBA" if img.mode in ("RGBA", "LA", "P") else "RGB")
    img.thumbnail((max_side, max_side))
    out = io.BytesIO()
    img.save(out, format="WEBP", quality=85, method=4)  # new file: no EXIF/GPS metadata carried over
    return ContentFile(out.getvalue(), name=f"{uuid.uuid4().hex}.webp")


DOCUMENT_TYPES = {b"%PDF": "pdf", b"\x89PNG": "png", b"\xff\xd8\xff": "jpg", b"RIFF": "webp"}


def validate_document(upload) -> ContentFile:
    """Receipts/evidence attachments: PDF or image, sniffed by magic bytes, renamed."""
    if upload.size > settings.UPLOAD_LIMITS["document_max_bytes"]:
        raise serializers.ValidationError("El archivo pesa más de 10 MB.")
    upload.seek(0)
    head = upload.read(8)
    upload.seek(0)
    ext = next((e for magic, e in DOCUMENT_TYPES.items() if head.startswith(magic)), None)
    if ext is None:
        raise serializers.ValidationError("Adjunta un archivo PDF, JPEG, PNG o WebP.")
    if ext != "pdf":
        return process_image(upload)
    data = upload.read()
    if b"/JavaScript" in data or b"/JS" in data or b"/Launch" in data:
        raise serializers.ValidationError("No se permiten archivos PDF con contenido activo.")
    return ContentFile(data, name=f"{uuid.uuid4().hex}.pdf")
