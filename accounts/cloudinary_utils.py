import cloudinary
import cloudinary.uploader
from django.conf import settings


def upload_to_cloudinary(file_obj, folder, resource_type="auto"):
    if getattr(settings, "CLOUDINARY_URL", None):
        cloudinary.config(cloudinary_url=settings.CLOUDINARY_URL, secure=True)
    else:
        storage_cfg = getattr(settings, "CLOUDINARY_STORAGE", {})
        cloudinary.config(
            cloud_name=storage_cfg.get("CLOUD_NAME"),
            api_key=storage_cfg.get("API_KEY"),
            api_secret=storage_cfg.get("API_SECRET"),
            secure=True,
        )

    result = cloudinary.uploader.upload(
        file_obj,
        folder=folder,
        resource_type=resource_type,
        use_filename=True,
        unique_filename=True,
    )
    return result["secure_url"]