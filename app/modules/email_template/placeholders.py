"""Post-generation placeholder substitution: the model is asked to emit specific
placeholder tokens, and this module swaps them for the real base64 asset data after
the fact.
"""

import base64
import re
from typing import List, Tuple

from app.modules.email_template.schemas import AssetIn

# Self-contained placeholder: avoids depending on any external placeholder-image service.
_FALLBACK_LOGO_SVG = (
    b"<svg xmlns='http://www.w3.org/2000/svg' width='150' height='50'>"
    b"<rect width='150' height='50' fill='#e2e8f0'/>"
    b"<text x='50%' y='50%' font-family='Arial, sans-serif' font-size='14' "
    b"fill='#64748b' text-anchor='middle' dominant-baseline='middle'>Logo</text>"
    b"</svg>"
)
_FALLBACK_LOGO_IMG = "data:image/svg+xml;base64," + base64.b64encode(_FALLBACK_LOGO_SVG).decode()

_LOGO_PLACEHOLDER_PATTERNS = [
    re.compile(r"\{\{\s*LOGO_PLACEHOLDER\s*\}\}", re.IGNORECASE),
    re.compile(r"\{\{\s*LOGO\s*\}\}", re.IGNORECASE),
    re.compile(r"LOGO_PLACEHOLDER", re.IGNORECASE),
    re.compile(r"\{\{LOGO\}\}", re.IGNORECASE),
]

_IMG_FALLBACK_PATTERN = re.compile(
    r'<img([^>]*?)src=["\']([^"\']*LOGO[^"\']*|placeholder[^"\']*|\{\{[^}]*\}\}[^"\']*)["\']([^>]*?)>',
    re.IGNORECASE,
)


def _is_image(mime_type: str) -> bool:
    return mime_type.startswith("image/")


def substitute_logo(body_html: str, logo_base64: str | None) -> Tuple[str, List[str]]:
    warnings: List[str] = []

    if logo_base64:
        if not logo_base64.startswith("data:image/"):
            warnings.append("Logo base64 data appears invalid (does not start with 'data:image/').")

        replaced = False
        for pattern in _LOGO_PLACEHOLDER_PATTERNS:
            if pattern.search(body_html):
                body_html = pattern.sub(lambda _m: logo_base64, body_html)
                replaced = True

        if not replaced:
            def _fallback_sub(match: re.Match) -> str:
                return f'<img{match.group(1)}src="{logo_base64}"{match.group(3)}>'

            new_html, count = _IMG_FALLBACK_PATTERN.subn(_fallback_sub, body_html)
            if count > 0:
                body_html = new_html
                replaced = True

        if not replaced:
            warnings.append("Logo was provided but no placeholder was found in the generated HTML.")
    else:
        replaced = False
        for pattern in _LOGO_PLACEHOLDER_PATTERNS:
            if pattern.search(body_html):
                body_html = pattern.sub(_FALLBACK_LOGO_IMG, body_html)
                replaced = True
        if not replaced:
            warnings.append("No logo provided and no logo placeholder was found in the generated HTML (nothing to replace).")

    return body_html, warnings


def substitute_assets(body_html: str, assets: List[AssetIn]) -> Tuple[str, List[str]]:
    warnings: List[str] = []

    for index, asset in enumerate(assets):
        if not (asset.data.startswith("data:image/") or asset.data.startswith("data:application/")):
            warnings.append(f"Asset '{asset.name}' has invalid data format and was skipped.")
            continue

        base_placeholder = f"ASSET_{index + 1}_{re.sub(r'[^A-Z0-9]', '_', asset.name.upper())}"
        placeholder_variations = [
            f"{{{{{base_placeholder}}}}}",
            f"{{{{ {base_placeholder} }}}}",
            base_placeholder,
            f"ASSET_{index + 1}",
            f"{{{{ASSET_{index + 1}}}}}",
            f"{{{{ ASSET_{index + 1} }}}}",
        ]

        replaced = False
        for placeholder in placeholder_variations:
            pattern = re.compile(re.escape(placeholder), re.IGNORECASE)
            if pattern.search(body_html):
                body_html = pattern.sub(lambda _m: asset.data, body_html)
                replaced = True

        if _is_image(asset.type) and not replaced:
            name_variations = [
                asset.name,
                re.sub(r"\.[^/.]+$", "", asset.name),
                f"image_{index + 1}",
                f"asset_{index + 1}",
            ]
            for name in name_variations:
                img_pattern = re.compile(
                    r'(<img[^>]*src=["\'])([^"\']*' + re.escape(name) + r'[^"\']*)(["\'][^>]*>)',
                    re.IGNORECASE,
                )
                if img_pattern.search(body_html):
                    body_html = img_pattern.sub(lambda m: f"{m.group(1)}{asset.data}{m.group(3)}", body_html)
                    replaced = True

        if not replaced:
            warnings.append(f"Asset '{asset.name}' placeholder was not found in the generated HTML.")

    return body_html, warnings
