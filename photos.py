"""
photos.py
Checks and saves item photos.
Every photo is opened and saved again as a new JPEG. This proves it is a real
picture, and removes hidden data such as the GPS location of a phone photo.
"""
import secrets

from PIL import Image, ImageOps

Image.MAX_IMAGE_PIXELS = 40_000_000      # refuse extremely large pictures


def save_photo(file, folder):
    """Save an uploaded photo. Returns its new file name, or None if not a photo."""
    try:
        image = Image.open(file.stream, formats=["JPEG", "PNG", "WEBP"])
        if image.width * image.height > Image.MAX_IMAGE_PIXELS:
            return None
        image = ImageOps.exif_transpose(image).convert("RGB")
        image.thumbnail((1200, 1200))
        name = secrets.token_hex(12) + ".jpg"      # never use the user's file name
        clean = Image.new("RGB", image.size)
        clean.paste(image)
        clean.save(folder / name, "JPEG", quality=82)
        return name
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return None


def delete_photo(name, folder):
    if name:
        try:
            (folder / name).unlink(missing_ok=True)
        except OSError:
            pass                 # Windows is still using the file; leaving it is harmless
