from __future__ import annotations

from storyvid.images.colab_image_client import generate_image_png_bytes

# The exact landscape-swap of the story pipeline's 1344x768 - a real trained SDXL bucket for
# playground-v2.5-1024px-aesthetic, not an arbitrary guess. Kept local (not in settings.py)
# since this is tied to the model's bucket set, not a delivery-format choice.
REEL_IMAGE_WIDTH = 768
REEL_IMAGE_HEIGHT = 1344

REEL_STYLE = (
    "19th-century Russian literary atmosphere, painterly and atmospheric, moody dramatic "
    "lighting, muted somber color palette, cinematic composition"
)


def generate_reel_illustration_png_bytes(image_prompt: str) -> bytes:
    full_prompt = f"{REEL_STYLE}. {image_prompt}"
    return generate_image_png_bytes(full_prompt, width=REEL_IMAGE_WIDTH, height=REEL_IMAGE_HEIGHT)
