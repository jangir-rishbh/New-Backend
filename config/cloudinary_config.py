import os
import cloudinary
import cloudinary.uploader

def configure_cloudinary():
    cloud_name = os.getenv("CLOUDINARY_CLOUD_NAME", "")
    api_key = os.getenv("CLOUDINARY_API_KEY", "")
    api_secret = os.getenv("CLOUDINARY_API_SECRET", "")

    if cloud_name and api_key and api_secret:
        cloudinary.config(
            cloud_name=cloud_name,
            api_key=api_key,
            api_secret=api_secret,
            secure=True
        )

configure_cloudinary()

def upload_image(file_obj, folder="mababa-cloth-store"):
    configure_cloudinary()
    return cloudinary.uploader.upload(file_obj, folder=folder)

