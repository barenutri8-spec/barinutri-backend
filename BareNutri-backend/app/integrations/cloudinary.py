from app.config import settings
from app.utils.logger import logger


class CloudinaryClient:
    def __init__(self):
        import cloudinary
        cloudinary.config(
            cloud_name=settings.CLOUDINARY_CLOUD_NAME,
            api_key=settings.CLOUDINARY_API_KEY,
            api_secret=settings.CLOUDINARY_API_SECRET,
        )
        self.cloudinary = cloudinary

    async def upload_image(self, file_path: str, folder: str = "barenutr") -> dict:
        try:
            result = self.cloudinary.uploader.upload(
                file_path,
                folder=folder,
                resource_type="image",
            )
            return {"url": result["secure_url"], "public_id": result["public_id"]}
        except Exception as e:
            logger.error(f"Cloudinary upload failed: {e}")
            raise

    async def delete_image(self, public_id: str) -> bool:
        try:
            self.cloudinary.uploader.destroy(public_id)
            return True
        except Exception as e:
            logger.error(f"Cloudinary delete failed: {e}")
            return False
