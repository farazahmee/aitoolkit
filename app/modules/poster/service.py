import io
import time
import random
from dataclasses import dataclass
from typing import Optional, Tuple, List, Union, Dict, Any

from PIL import Image as PILImage, ImageFilter

from google import genai
from google.genai import types
from google.genai.errors import APIError, ServerError

from app.core.config import get_settings

# =========================
# Constraints
# =========================
BANNER_MAX = (1684, 1191)
POSTER_MAX = (1191, 1684)
THUMB_MAX = (340, 200)

MAX_OUTPUT_BYTES = 2 * 1024 * 1024  # 2MB for main output
MAX_THUMB_BYTES = 600 * 1024        # thumbnail cap


# =========================
# Model profiles
# =========================
MODEL_PROFILES: Dict[str, Dict[str, Any]] = {
    "nano_banana": {
        "display_name": "Nano Banana (fast)",
        "model": "gemini-2.5-flash-image",
        "build_image_config": lambda aspect_ratio: types.ImageConfig(aspect_ratio=aspect_ratio),
        "max_retries": 3,
    },
    "nano_banana_pro": {
        "display_name": "Nano Banana Pro (high fidelity)",
        "model": "gemini-3-pro-image-preview",
        "build_image_config": lambda aspect_ratio: types.ImageConfig(aspect_ratio=aspect_ratio),
        "max_retries": 3,
    },
}


# =========================
# Types
# =========================
@dataclass
class GenerateRequest:
    instructions: str
    type: str  # "banner" | "poster"
    font_selection: Optional[str] = None
    output_language: Optional[str] = None


# =========================
# Helpers
# =========================
def target_size(type_: str) -> Tuple[int, int]:
    t = type_.lower().strip()
    if t == "banner":
        return BANNER_MAX
    if t == "poster":
        return POSTER_MAX
    raise ValueError("type must be 'banner' or 'poster'")


def pick_aspect_ratio(type_: str) -> str:
    t = type_.lower().strip()
    if t == "banner":
        return "4:3"
    if t == "poster":
        return "3:4"
    raise ValueError("type must be 'banner' or 'poster'")


def build_prompt(req: GenerateRequest, out_wh: Tuple[int, int], has_logo: bool, has_sample: bool) -> str:
    w, h = out_wh
    parts = [
        "You are a professional graphic designer.",
        f"Design a high-quality {req.type.upper()} image.",
        "Make it clean, modern, and readable.",
        "Use a clear hierarchy: headline, subheadline, details, CTA.",
        "Avoid tiny text; keep generous padding/safe margins.",
        f"Final output will be resized/cropped to exactly {w}x{h}px.",
        "",
        f"User instructions:\n{req.instructions}",
    ]

    if req.output_language:
        parts.append(f"\nAll visible text must be in: {req.output_language}.")
        if req.output_language.strip().lower() == "ar":
            parts.append(
                "Arabic must be right-to-left (RTL). Ensure correct Arabic letter shaping and connected characters."
            )

    if req.font_selection:
        parts.append(
            f"\nFont preference: {req.font_selection}. "
            "If the exact font isn't available, use a visually similar modern font."
        )

    if has_logo:
        parts.append("\nA logo image is provided. Integrate it cleanly with padding (top-left/top-right).")

    if has_sample:
        parts.append("\nA reference image is provided. Match its style/palette/layout feel (not identical).")

    return "\n".join(parts)


def bytes_to_pil_image(file_bytes: bytes) -> PILImage.Image:
    return PILImage.open(io.BytesIO(file_bytes)).convert("RGBA")


def center_crop_to_aspect(img: PILImage.Image, target_wh: Tuple[int, int]) -> PILImage.Image:
    target_w, target_h = target_wh
    target_ratio = target_w / target_h

    w, h = img.size
    current_ratio = w / h

    if current_ratio > target_ratio:
        new_w = int(h * target_ratio)
        left = (w - new_w) // 2
        box = (left, 0, left + new_w, h)
    else:
        new_h = int(w / target_ratio)
        top = (h - new_h) // 2
        box = (0, top, w, top + new_h)

    cropped = img.crop(box)
    return cropped.resize((target_w, target_h), PILImage.Resampling.LANCZOS)


def make_thumbnail_with_bg(img: PILImage.Image, thumb_wh: Tuple[int, int] = THUMB_MAX) -> PILImage.Image:
    tw, th = thumb_wh
    base = img.convert("RGBA")

    bg = base.copy()
    w, h = bg.size
    bg_ratio = tw / th
    r = w / h

    if r > bg_ratio:
        new_h = th
        new_w = int(th * r)
    else:
        new_w = tw
        new_h = int(tw / r)

    bg = bg.resize((new_w, new_h), PILImage.Resampling.LANCZOS)
    left = (new_w - tw) // 2
    top = (new_h - th) // 2
    bg = bg.crop((left, top, left + tw, top + th))
    bg = bg.filter(ImageFilter.GaussianBlur(radius=12))

    fg = base.copy()
    fg.thumbnail((int(tw * 0.92), int(th * 0.92)), PILImage.Resampling.LANCZOS)
    fx, fy = fg.size
    px = (tw - fx) // 2
    py = (th - fy) // 2

    out = bg
    out.alpha_composite(fg, (px, py))
    return out


def jpeg_bytes_under_limit(img: PILImage.Image, max_bytes: int) -> Tuple[bytes, Tuple[int, int], int]:
    rgb = img.convert("RGB")
    best_data, best_size = None, rgb.size

    current = rgb
    for _ in range(12):
        for quality in [92, 90, 88, 85, 82, 80, 78, 75, 72, 70, 68, 65, 62, 60]:
            buf = io.BytesIO()
            current.save(buf, format="JPEG", quality=quality, optimize=True, progressive=True)
            data = buf.getvalue()
            if best_data is None or len(data) < len(best_data):
                best_data, best_size = data, current.size
            if len(data) <= max_bytes:
                return data, current.size, len(data)

        w, h = current.size
        next_w, next_h = max(1, int(w * 0.9)), max(1, int(h * 0.9))
        if (next_w, next_h) == (w, h) or min(next_w, next_h) < 32:
            break
        current = current.resize((next_w, next_h), PILImage.Resampling.LANCZOS)

    return best_data, best_size, len(best_data)


def is_transient_overload(err: Exception) -> bool:
    msg = str(err).lower()
    return ("503" in msg) or ("unavailable" in msg) or ("overloaded" in msg)


class ModelDeclinedError(RuntimeError):
    """Raised when Gemini processed the request but declined to produce an image
    (e.g. safety filters, prohibited content, or an unworkable prompt)."""


def extract_first_pil_image(response) -> PILImage.Image:
    candidates = getattr(response, "candidates", None) or []
    finish_reason = None
    if candidates:
        finish_reason = getattr(candidates[0], "finish_reason", None)

    if not getattr(response, "parts", None):
        if finish_reason is not None and str(finish_reason) not in ("FinishReason.STOP", "1", "STOP"):
            raise ModelDeclinedError(
                f"Model declined to generate an image (reason: {finish_reason}). "
                "Try more descriptive instructions or a different model profile."
            )
        raise ModelDeclinedError(
            "Model returned no image and no reason was given. Try more descriptive instructions."
        )

    for part in response.parts:
        inline = getattr(part, "inline_data", None)
        if inline is None:
            continue
        data = getattr(inline, "data", None)
        if data:
            return PILImage.open(io.BytesIO(data)).convert("RGBA")

    raise ModelDeclinedError(
        f"Model returned no image bytes (reason: {finish_reason}). Try different prompt or model profile."
    )


# =========================
# Main service function
# =========================
def generate_image_and_thumbnail(
    req: GenerateRequest,
    profile: str,
    logo_bytes: Optional[bytes] = None,
    sample_bytes: Optional[bytes] = None,
) -> Dict[str, Any]:
    settings = get_settings()
    api_key = settings.gemini_api_key
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY missing (set in the environment).")

    profile_key = profile.strip().lower()
    if profile_key not in MODEL_PROFILES:
        raise ValueError(f"Unknown profile '{profile_key}'. Choose from: {list(MODEL_PROFILES.keys())}")

    prof = MODEL_PROFILES[profile_key]
    client = genai.Client(api_key=api_key)

    out_wh = target_size(req.type)
    aspect_ratio = pick_aspect_ratio(req.type)
    prompt = build_prompt(req, out_wh, has_logo=bool(logo_bytes), has_sample=bool(sample_bytes))

    contents: List[Union[str, PILImage.Image]] = [prompt]
    warnings: List[str] = []

    if sample_bytes:
        try:
            contents.append(bytes_to_pil_image(sample_bytes))
        except Exception:
            warnings.append("Sample file could not be decoded as an image and was ignored.")

    if logo_bytes:
        try:
            contents.append(bytes_to_pil_image(logo_bytes))
        except Exception:
            warnings.append("Logo file could not be decoded as an image and was ignored.")

    max_retries = int(prof.get("max_retries", 3))

    started = time.time()
    for attempt in range(max_retries):
        try:
            response = client.models.generate_content(
                model=prof["model"],
                contents=contents,
                config=types.GenerateContentConfig(
                    response_modalities=["IMAGE"],
                    image_config=prof["build_image_config"](aspect_ratio),
                ),
            )

            gen_img = extract_first_pil_image(response)

            final_img = center_crop_to_aspect(gen_img, out_wh)
            image_bytes, final_size, image_len = jpeg_bytes_under_limit(final_img, MAX_OUTPUT_BYTES)

            thumb_img = make_thumbnail_with_bg(final_img, THUMB_MAX)
            thumb_bytes, thumb_size, thumb_len = jpeg_bytes_under_limit(thumb_img, MAX_THUMB_BYTES)

            elapsed_ms = int((time.time() - started) * 1000)

            return {
                "image_bytes": image_bytes,
                "thumb_bytes": thumb_bytes,
                "warnings": warnings,
                "meta": {
                    "type": req.type,
                    "profile": profile_key,
                    "model_used": prof["model"],
                    "width": final_size[0],
                    "height": final_size[1],
                    "size_bytes": image_len,
                    "thumb_width": thumb_size[0],
                    "thumb_height": thumb_size[1],
                    "thumb_size_bytes": thumb_len,
                    "elapsed_ms": elapsed_ms,
                },
            }

        except (ServerError, APIError, Exception) as e:
            if is_transient_overload(e) and attempt < max_retries - 1:
                sleep_s = min(20, (2 ** attempt) + random.uniform(0.5, 1.5))
                time.sleep(sleep_s)
                continue
            raise
