"""Builds the AI-facing prompt text for phishing-simulation email template generation."""

import re
from typing import Dict

from app.modules.email_template.constants import DESIGN_COMPLEXITY, DESIGN_STYLES
from app.modules.email_template.schemas import AssetIn, GenerateTemplateRequest

_BASE_INSTRUCTIONS: Dict[str, str] = {
    "simple": """DESIGN STYLE: Simple and Minimal
- Use clean, basic layouts with minimal styling
- Simple color scheme (1-2 colors maximum)
- Basic typography, no fancy fonts
- Simple borders and spacing
- No gradients, shadows, or complex effects
- Focus on readability and simplicity""",
    "professional": """DESIGN STYLE: Professional and Corporate
- Clean, structured layout with clear sections
- Professional color palette (2-3 complementary colors)
- Standard corporate typography
- Subtle borders, shadows, and spacing
- Simple gradients or solid colors
- Clear visual hierarchy with proper spacing
- Professional button styling""",
    "sophisticated": """DESIGN STYLE: Sophisticated and Premium
- Complex, multi-layered layouts with visual depth
- Rich color palettes with gradients and overlays
- Image collages with overlapping frames (rounded corners, shadows, transforms)
- Gradient backgrounds (linear-gradient, radial-gradient, or wave patterns using SVG/clip-path)
- Advanced typography with varied font weights and sizes
- Multiple visual sections with different background treatments
- Sophisticated button designs with hover effects
- Decorative elements (waves, shapes, patterns, SVG graphics)
- Professional image integration with creative layouts (overlapping, rounded frames, shadows)
- Rich shadows, borders, and visual effects (box-shadow, text-shadow, opacity)
- Example structure:
  * Header section with gradient background (linear-gradient from purple/magenta to teal/green with wave pattern)
  * Image collage section with overlapping rounded rectangular frames containing travel/destination images
  * Body section with solid teal background and well-spaced typography
  * Prominent CTA button with dark blue background
  * Footer with branded elements and color transition bar
- Use CSS transforms (translate, scale) for overlapping elements
- Implement sophisticated color transitions between sections""",
    "modern": """DESIGN STYLE: Modern and Contemporary
- Bold, creative layouts with asymmetric elements
- Vibrant color schemes with high contrast
- Modern typography with bold headings
- Creative use of whitespace
- Geometric shapes and patterns
- Modern button styles (rounded, with shadows)
- Contemporary image treatments
- Bold visual hierarchy""",
    "premium": """DESIGN STYLE: Premium and Luxury
- Ultra-sophisticated layouts with multiple visual layers
- Rich, luxurious color palettes (deep purples, teals, golds, magentas)
- Complex gradient backgrounds with wave patterns (using CSS gradients and SVG)
- Image collages with sophisticated overlapping techniques (rounded frames, shadows, transforms)
- Premium typography with elegant spacing and hierarchy
- Multiple background sections with different treatments (gradients, solids, patterns)
- Luxury button designs with premium styling (gradients, shadows, hover effects)
- Decorative elements and sophisticated patterns (SVG waves, geometric shapes)
- Professional branding integration with logo placement
- Rich visual effects (shadows, glows, overlays, opacity transitions)
- Advanced CSS: Use transform, opacity, z-index for layering
- Example structure:
  * Header: Gradient from deep purple/magenta fading to violet, transitioning to teal wave pattern
  * Image collage: Overlapping rounded rectangular frames (border-radius: 12-16px) with box-shadow, containing destination images
  * Body: Solid teal/green background with professional typography and spacing
  * CTA: Dark blue button with rounded corners and shadow
  * Footer: Branded signature pill shape and logo with color transition bar
- Implement sophisticated visual hierarchy with varying section heights and backgrounds""",
}

_COMPLEXITY_INSTRUCTIONS: Dict[int, str] = {
    1: """COMPLEXITY LEVEL 1 (Minimal):
- Single column layout
- Basic HTML structure
- Minimal CSS styling
- Simple colors and fonts
- No advanced effects""",
    2: """COMPLEXITY LEVEL 2 (Standard):
- Structured multi-section layout
- Standard CSS with borders and padding
- Simple color scheme
- Basic button styling
- Standard image placement""",
    3: """COMPLEXITY LEVEL 3 (Enhanced):
- Multi-column layouts using flexbox
- Gradient backgrounds
- Box shadows and rounded corners
- Enhanced typography
- Styled buttons with hover effects
- Image integration with styling""",
    4: """COMPLEXITY LEVEL 4 (Advanced):
- Complex grid/flexbox layouts
- Multiple gradient sections
- Advanced CSS effects (transforms, overlays)
- Image collages with overlapping elements
- Sophisticated color transitions
- Multiple visual layers
- Creative typography treatments""",
    5: """COMPLEXITY LEVEL 5 (Premium):
- Ultra-complex multi-layered layouts
- Sophisticated gradient backgrounds with wave patterns
- Image collages with overlapping rounded frames
- Multiple background sections with different treatments
- Advanced CSS animations and effects
- Premium visual hierarchy
- Luxury design elements
- Professional branding integration
- Rich visual depth and sophistication""",
}

_DESIGN_STYLE_BY_ID = {s["id"]: s for s in DESIGN_STYLES}
_DESIGN_COMPLEXITY_BY_ID = {c["id"]: c for c in DESIGN_COMPLEXITY}


def build_design_instructions(style: str, complexity: int) -> str:
    style_instruction = _BASE_INSTRUCTIONS.get(style, _BASE_INSTRUCTIONS["professional"])
    complexity_instruction = _COMPLEXITY_INSTRUCTIONS.get(complexity, _COMPLEXITY_INSTRUCTIONS[2])

    return f"""{style_instruction}

{complexity_instruction}

DESIGN IMPLEMENTATION GUIDELINES:
- Use inline CSS for all styling (email client compatibility)
- For complexity levels 3-5, use modern CSS: gradients (linear-gradient, radial-gradient), box-shadow, border-radius, transform, opacity
- For sophisticated/premium styles, create visual depth with overlapping elements, gradient transitions, and layered backgrounds
- Use flexbox for layouts (display: flex, flex-direction, justify-content, align-items)
- Implement responsive design considerations
- Ensure proper color contrast for readability
- Use professional spacing and padding
- Create clear visual hierarchy with typography and spacing"""


def _asset_placeholder(index: int, asset: AssetIn) -> str:
    safe_name = re.sub(r"[^A-Z0-9]", "_", asset.name.upper())
    return f"{{{{ASSET_{index + 1}_{safe_name}}}}}"


def _is_image(mime_type: str) -> bool:
    return mime_type.startswith("image/")


def _build_language_prompt(language: str) -> str:
    if language == "bilingual":
        return (
            "The template must be bilingual, containing both English and Arabic content in a "
            "clear, side-by-side or stacked professional layout. Ensure correct Right-to-Left "
            "(RTL) formatting for the Arabic sections."
        )
    if language == "arabic":
        return (
            "The template must be entirely in Arabic. Ensure correct Right-to-Left (RTL) "
            "formatting and use professional Arabic business terminology."
        )
    return "The template must be in English."


def _build_asset_info(assets: list) -> str:
    if not assets:
        return ""

    lines = []
    for index, asset in enumerate(assets):
        placeholder = _asset_placeholder(index, asset)
        kind = "Image asset" if _is_image(asset.type) else "File asset"
        lines.append(f"- {placeholder}: {asset.name} ({asset.type}) - {kind}")
    asset_list = "\n".join(lines)

    src_options = " or ".join(_asset_placeholder(i, a) for i, a in enumerate(assets))

    return f"""

Available Assets (use these placeholders in the template where appropriate):
{asset_list}

When using assets in the template:
- For images: Use <img> tags with src="{src_options}" where appropriate
- For other files: Reference them in links or as attachments using the placeholder
- Use assets contextually based on the scenario (e.g., invoice images for invoice scenarios, security badges for IT alerts, etc.)"""


def build_generation_prompt(req: GenerateTemplateRequest, selected_scenario_label: str) -> str:
    language_prompt = _build_language_prompt(req.language)

    selected_style = _DESIGN_STYLE_BY_ID.get(req.design_style, _DESIGN_STYLE_BY_ID["professional"])
    selected_complexity = _DESIGN_COMPLEXITY_BY_ID.get(req.design_complexity, _DESIGN_COMPLEXITY_BY_ID["standard"])

    design_instructions = build_design_instructions(selected_style["id"], selected_complexity["level"])
    asset_info = _build_asset_info(req.assets)

    asset_placeholder_line = ""
    if req.assets:
        placeholders = ", ".join(_asset_placeholder(i, a) for i, a in enumerate(req.assets))
        asset_placeholder_line = (
            f"6. Use the provided asset placeholders EXACTLY as specified: {placeholders}. "
            "Use these exact placeholders in <img> src attributes or other appropriate locations."
        )

    return f"""Generate a realistic phishing simulation email template for a company called "{req.customer_name}".

        Scenario: {selected_scenario_label}
        Tone: {req.tone}
        Language Requirement: {language_prompt}
        Design Style: {selected_style.get('label', 'Professional')} ({selected_style.get('description', '')})
        Design Complexity Level: {selected_complexity.get('label', 'Standard')} (Level {selected_complexity.get('level', 2)}/5)
        Additional Context: {req.additional_details}{asset_info}

        {design_instructions}

        The template must include:
        1. A realistic subject line (translated or bilingual as per language choice).
        2. HTML code with inline CSS following the design style and complexity level specified above.
        3. A placeholder for a company logo - CRITICAL: You MUST use exactly this format: src="{{{{LOGO_PLACEHOLDER}}}}" in an <img> tag. Do not use any other format or variation.
        4. A realistic sender name and "from" email address.
        5. A convincing call to action (a link or button) that would lead to a "training landing page".
        {asset_placeholder_line}

        CRITICAL PLACEHOLDER REQUIREMENTS:
        - Logo placeholder: MUST be exactly "{{{{LOGO_PLACEHOLDER}}}}" (case-sensitive, no spaces)
        - Asset placeholders: MUST use the exact format provided above, no variations
        - Placeholders will be replaced with actual base64-encoded images, so use them in src attributes of <img> tags

        IMPORTANT DESIGN REQUIREMENTS:
        - Follow the design style and complexity level exactly as specified
        - Use modern CSS techniques (gradients, shadows, transforms, flexbox, grid) when complexity level is 3 or higher
        - For sophisticated/premium designs (complexity 4-5), you MUST include:
          * Image collages with overlapping rounded frames (use transform: translate, border-radius, box-shadow)
          * Gradient backgrounds with transitions (linear-gradient, radial-gradient)
          * Wave patterns or decorative shapes (using CSS clip-path or SVG)
          * Multiple visual layers with different background treatments
          * Rich shadows and visual depth (box-shadow with multiple layers)
          * Professional typography hierarchy
        - For simple designs (complexity 1-2), keep it minimal and clean
        - Ensure all design elements are email-client compatible (use inline CSS, avoid complex selectors, test with common email clients)
        - Make the design visually appealing and professional according to the selected style
        - If additional context provides specific design instructions, prioritize and incorporate them
        - Use the provided assets creatively, especially for sophisticated designs (create image collages, overlapping frames, etc.)

        Format your response as a JSON object with strictly these keys: "subject" and "bodyHtml".
        Do not include markdown code blocks, just the raw JSON."""
