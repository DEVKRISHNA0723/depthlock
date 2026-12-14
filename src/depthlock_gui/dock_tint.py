from __future__ import annotations

import colorsys
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps

NEUTRAL_DOCK_PALETTE: dict[str, str] = {
    "dockBgColor": "#0D0E12",
    "dockTextColor": "#F4F4F5",
    "dockMutedTextColor": "#A1A1AA",
    "dockBorderColor": "#24FFFFFF",
    "dockFieldBgColor": "#14FFFFFF",
    "dockAccentColor": "#B7CEF1",
}

DARK_TEXT_RGB = (9, 9, 11)
LIGHT_TEXT_RGB = (244, 244, 245)


def parse_hex_rgb(value: str) -> tuple[int, int, int] | None:
    s = value.strip()
    if not s.startswith("#"):
        return None
    hex_part = s[1:]
    if len(hex_part) == 6:
        raw = hex_part
    elif len(hex_part) == 8:
        raw = hex_part[2:]
    else:
        return None
    try:
        r = int(raw[0:2], 16)
        g = int(raw[2:4], 16)
        b = int(raw[4:6], 16)
    except ValueError:
        return None
    return (r, g, b)


def format_hex_rgb(rgb: tuple[int, int, int]) -> str:
    return f"#{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}"


def format_hex_argb(alpha: float, rgb: tuple[int, int, int]) -> str:
    a = max(0, min(255, int(round(alpha * 255.0))))
    return f"#{a:02X}{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}"


def _srgb_to_linear(channel: int) -> float:
    s = max(0, min(255, int(channel))) / 255.0
    if s <= 0.04045:
        return s / 12.92
    return ((s + 0.055) / 1.055) ** 2.4


def relative_luminance(rgb: tuple[int, int, int]) -> float:
    r = _srgb_to_linear(rgb[0])
    g = _srgb_to_linear(rgb[1])
    b = _srgb_to_linear(rgb[2])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(fg: tuple[int, int, int], bg: tuple[int, int, int]) -> float:
    l1 = relative_luminance(fg)
    l2 = relative_luminance(bg)
    hi, lo = (l1, l2) if l1 >= l2 else (l2, l1)
    return (hi + 0.05) / (lo + 0.05)


def composite_over(
    fg_rgb: tuple[int, int, int], alpha: float, bg_rgb: tuple[int, int, int]
) -> tuple[int, int, int]:
    a = max(0.0, min(1.0, float(alpha)))
    return (
        max(0, min(255, int(round(fg_rgb[0] * a + bg_rgb[0] * (1.0 - a))))),
        max(0, min(255, int(round(fg_rgb[1] * a + bg_rgb[1] * (1.0 - a))))),
        max(0, min(255, int(round(fg_rgb[2] * a + bg_rgb[2] * (1.0 - a))))),
    )


def mix_rgb(
    a_rgb: tuple[int, int, int], b_rgb: tuple[int, int, int], weight_a: float
) -> tuple[int, int, int]:
    w = max(0.0, min(1.0, float(weight_a)))
    return (
        max(0, min(255, int(round(a_rgb[0] * w + b_rgb[0] * (1.0 - w))))),
        max(0, min(255, int(round(a_rgb[1] * w + b_rgb[1] * (1.0 - w))))),
        max(0, min(255, int(round(a_rgb[2] * w + b_rgb[2] * (1.0 - w))))),
    )


def _hls_to_rgb_int(h: float, l_val: float, s: float) -> tuple[int, int, int]:
    rf, gf, bf = colorsys.hls_to_rgb(h % 1.0, max(0.0, min(1.0, l_val)), max(0.0, min(1.0, s)))
    return (
        max(0, min(255, int(round(rf * 255.0)))),
        max(0, min(255, int(round(gf * 255.0)))),
        max(0, min(255, int(round(bf * 255.0)))),
    )


def sample_dock_backdrop(
    wallpaper_path: str, output_width: int = 1920, output_height: int = 1080
) -> dict[str, Any] | None:
    if not wallpaper_path:
        return None
    p = Path(wallpaper_path)
    if not p.is_file():
        return None
    try:
        with Image.open(p) as opened:
            im = ImageOps.exif_transpose(opened).convert("RGB")
            src_w, src_h = im.size
            if src_w <= 0 or src_h <= 0:
                return None
            target_aspect = max(1, int(output_width)) / max(1, int(output_height))
            src_aspect = src_w / src_h
            if src_aspect > target_aspect:
                crop_w = max(1, int(round(src_h * target_aspect)))
                left = max(0, (src_w - crop_w) // 2)
                im = im.crop((left, 0, min(src_w, left + crop_w), src_h))
            elif src_aspect < target_aspect:
                crop_h = max(1, int(round(src_w / target_aspect)))
                top = max(0, (src_h - crop_h) // 2)
                im = im.crop((0, top, src_w, min(src_h, top + crop_h)))

            sample_w = 240
            sample_h = max(60, int(round(sample_w / target_aspect)))
            resized = im.resize((sample_w, sample_h), Image.Resampling.BILINEAR)
            dock_box = (
                int(sample_w * 0.32),
                int(sample_h * 0.74),
                int(sample_w * 0.68),
                int(sample_h * 0.96),
            )
            dock_crop = resized.crop(dock_box)
            if hasattr(dock_crop, "get_flattened_data"):
                pixels = list(dock_crop.get_flattened_data())
            else:
                pixels = list(dock_crop.getdata())
    except OSError:
        return None

    if not pixels:
        return None

    n = len(pixels)
    mean_rgb = (
        int(round(sum(px[0] for px in pixels) / n)),
        int(round(sum(px[1] for px in pixels) / n)),
        int(round(sum(px[2] for px in pixels) / n)),
    )

    hue_weights = [0.0] * 24
    chroma_count = 0
    spread_sum = 0
    for r, g, b in pixels:
        spread = max(r, g, b) - min(r, g, b)
        spread_sum += spread
        h, l_val, s = colorsys.rgb_to_hls(r / 255.0, g / 255.0, b / 255.0)
        if spread >= 18 and 0.06 <= l_val <= 0.94 and s >= 0.14:
            chroma_count += 1
            bucket = int(h * 24.0) % 24
            hue_weights[bucket] += s

    _, mean_l, mean_s = colorsys.rgb_to_hls(
        mean_rgb[0] / 255.0, mean_rgb[1] / 255.0, mean_rgb[2] / 255.0
    )
    mean_h = colorsys.rgb_to_hls(
        mean_rgb[0] / 255.0, mean_rgb[1] / 255.0, mean_rgb[2] / 255.0
    )[0]
    avg_spread = spread_sum / n
    is_low_color = (chroma_count / n) < 0.08 or avg_spread < 12.0

    if not is_low_color:
        best_bucket = max(range(24), key=lambda idx: hue_weights[idx])
        dominant_hue = (best_bucket + 0.5) / 24.0
        target_s = max(0.18, min(0.42, max(mean_s, 0.24)))
    else:
        dominant_hue = mean_h
        target_s = 0.0 if avg_spread <= 4.0 else min(0.08, mean_s)

    backdrop_lum = relative_luminance(mean_rgb)
    auto_l = 0.86 if backdrop_lum >= 0.45 else 0.14
    auto_seed_rgb = _hls_to_rgb_int(dominant_hue, auto_l, target_s)

    return {
        "backdrop_rgb": mean_rgb,
        "seed_rgb": auto_seed_rgb,
        "dominant_hue": dominant_hue,
        "is_low_color": is_low_color,
    }


def _passes_min_contrast(
    text_rgb: tuple[int, int, int],
    bg_rgb: tuple[int, int, int],
    backdrop_rgb: tuple[int, int, int],
    dock_opacity: float,
    min_ratio: float = 5.2,
) -> bool:
    comp_rgb = composite_over(bg_rgb, dock_opacity, backdrop_rgb)
    return (
        contrast_ratio(text_rgb, bg_rgb) >= min_ratio
        and contrast_ratio(text_rgb, comp_rgb) >= min_ratio
    )


def _select_contrasting_glass(
    seed_rgb: tuple[int, int, int],
    backdrop_rgb: tuple[int, int, int],
    dock_opacity: float,
) -> tuple[tuple[int, int, int], tuple[int, int, int], bool]:
    seed_lum = relative_luminance(seed_rgb)
    prefer_dark_text = seed_lum > 0.30
    ordered_texts = (
        (DARK_TEXT_RGB, LIGHT_TEXT_RGB)
        if prefer_dark_text
        else (LIGHT_TEXT_RGB, DARK_TEXT_RGB)
    )
    for txt in ordered_texts:
        if _passes_min_contrast(txt, seed_rgb, backdrop_rgb, dock_opacity, min_ratio=5.2):
            return seed_rgb, txt, False

    seed_h, seed_l, seed_s = colorsys.rgb_to_hls(
        seed_rgb[0] / 255.0, seed_rgb[1] / 255.0, seed_rgb[2] / 255.0
    )

    best_score: float | None = None
    best_pair: tuple[tuple[int, int, int], tuple[int, int, int]] | None = None

    for sat_scale, sat_penalty in ((1.0, 0.0), (0.5, 0.25), (0.0, 0.6)):
        cand_s = seed_s * sat_scale
        for step in range(101):
            cand_l = step / 100.0
            cand_rgb = _hls_to_rgb_int(seed_h, cand_l, cand_s)
            for txt in (LIGHT_TEXT_RGB, DARK_TEXT_RGB):
                if _passes_min_contrast(txt, cand_rgb, backdrop_rgb, dock_opacity, min_ratio=5.2):
                    txt_wants_light = txt == DARK_TEXT_RGB
                    polarity_penalty = 0.0 if (txt_wants_light == prefer_dark_text) else 0.12
                    score = abs(cand_l - seed_l) + sat_penalty + polarity_penalty
                    if best_score is None or score < best_score:
                        best_score = score
                        best_pair = (cand_rgb, txt)

    if best_pair is not None:
        return best_pair[0], best_pair[1], True

    dark_comp = composite_over((0, 0, 0), dock_opacity, backdrop_rgb)
    light_comp = composite_over((255, 255, 255), dock_opacity, backdrop_rgb)
    if contrast_ratio(LIGHT_TEXT_RGB, dark_comp) >= contrast_ratio(DARK_TEXT_RGB, light_comp):
        return (13, 14, 18), LIGHT_TEXT_RGB, True
    return (242, 244, 248), DARK_TEXT_RGB, True


def _resolve_muted_text(
    text_rgb: tuple[int, int, int],
    bg_rgb: tuple[int, int, int],
    backdrop_rgb: tuple[int, int, int],
    dock_opacity: float,
) -> tuple[int, int, int]:
    comp_rgb = composite_over(bg_rgb, dock_opacity, backdrop_rgb)
    for weight in (0.68, 0.75, 0.82, 0.88, 0.94, 1.0):
        cand = mix_rgb(text_rgb, bg_rgb, weight)
        if contrast_ratio(cand, bg_rgb) >= 4.55 and contrast_ratio(cand, comp_rgb) >= 4.55:
            return cand
    return text_rgb


def _resolve_field_bg(
    text_rgb: tuple[int, int, int],
    bg_rgb: tuple[int, int, int],
    backdrop_rgb: tuple[int, int, int],
    dock_opacity: float,
) -> str:
    comp_rgb = composite_over(bg_rgb, dock_opacity, backdrop_rgb)
    is_dark_glass = text_rgb == LIGHT_TEXT_RGB
    primary_overlay = (255, 255, 255) if is_dark_glass else DARK_TEXT_RGB
    fallback_overlay = DARK_TEXT_RGB if is_dark_glass else (255, 255, 255)
    for overlay_rgb in (primary_overlay, fallback_overlay):
        for alpha in (0.10, 0.08, 0.06, 0.04):
            over_glass = composite_over(overlay_rgb, alpha, bg_rgb)
            over_comp = composite_over(overlay_rgb, alpha, comp_rgb)
            if contrast_ratio(text_rgb, over_glass) >= 4.55 and contrast_ratio(text_rgb, over_comp) >= 4.55:
                return format_hex_argb(alpha, overlay_rgb)
    return format_hex_argb(0.0, primary_overlay)


def _qml_perceived_brightness(rgb: tuple[int, int, int]) -> float:
    return (0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]) / 255.0


def _resolve_accent_color(
    base_accent_hex: str,
    seed_rgb: tuple[int, int, int],
    is_dark_glass: bool,
    is_low_color: bool,
) -> tuple[int, int, int]:
    base_rgb = parse_hex_rgb(base_accent_hex) or (183, 206, 241)
    if is_low_color:
        seed_rgb_use = base_rgb
    else:
        seed_h, _, _ = colorsys.rgb_to_hls(
            seed_rgb[0] / 255.0, seed_rgb[1] / 255.0, seed_rgb[2] / 255.0
        )
        _, base_l, base_s = colorsys.rgb_to_hls(
            base_rgb[0] / 255.0, base_rgb[1] / 255.0, base_rgb[2] / 255.0
        )
        seed_rgb_use = _hls_to_rgb_int(seed_h, base_l, max(0.32, min(0.68, base_s)))

    h, orig_l, s = colorsys.rgb_to_hls(
        seed_rgb_use[0] / 255.0, seed_rgb_use[1] / 255.0, seed_rgb_use[2] / 255.0
    )
    target_btn_text = DARK_TEXT_RGB if is_dark_glass else LIGHT_TEXT_RGB
    cand = seed_rgb_use
    if contrast_ratio(target_btn_text, cand) >= 4.8 and (
        (_qml_perceived_brightness(cand) > 0.58) == (target_btn_text == DARK_TEXT_RGB)
    ):
        return cand

    best_rgb: tuple[int, int, int] | None = None
    best_dist: float | None = None
    for step in range(101):
        cand_l = step / 100.0
        rgb = _hls_to_rgb_int(h, cand_l, s)
        lbl_rgb = DARK_TEXT_RGB if _qml_perceived_brightness(rgb) > 0.58 else LIGHT_TEXT_RGB
        if lbl_rgb != target_btn_text:
            continue
        if contrast_ratio(lbl_rgb, rgb) >= 4.8:
            dist = abs(cand_l - orig_l)
            if best_dist is None or dist < best_dist:
                best_dist = dist
                best_rgb = rgb

    if best_rgb is not None:
        return best_rgb
    return (183, 206, 241) if is_dark_glass else (30, 58, 138)


def resolve_dock_palette(
    mode: str,
    wallpaper_path: str = "",
    custom_color: str = "#1E293B",
    dock_opacity: float = 0.85,
    output_width: int = 1920,
    output_height: int = 1080,
    accent_color: str = "#B7CEF1",
) -> dict[str, Any]:
    if mode not in ("auto", "custom"):
        return {**NEUTRAL_DOCK_PALETTE, "adjusted": False}

    opacity = max(0.30, min(1.00, float(dock_opacity)))
    sample = sample_dock_backdrop(wallpaper_path, output_width, output_height)
    backdrop_rgb = sample["backdrop_rgb"] if sample else (18, 22, 32)
    is_low_color = bool(sample["is_low_color"]) if sample else True

    if mode == "custom":
        seed_rgb = parse_hex_rgb(custom_color) or (30, 41, 59)
        custom_hls = colorsys.rgb_to_hls(seed_rgb[0] / 255.0, seed_rgb[1] / 255.0, seed_rgb[2] / 255.0)
        accent_low_color = custom_hls[2] < 0.08
    else:
        seed_rgb = sample["seed_rgb"] if sample else (19, 24, 34)
        accent_low_color = is_low_color

    bg_rgb, text_rgb, adjusted = _select_contrasting_glass(seed_rgb, backdrop_rgb, opacity)
    muted_rgb = _resolve_muted_text(text_rgb, bg_rgb, backdrop_rgb, opacity)
    is_dark_glass = text_rgb == LIGHT_TEXT_RGB
    border_hex = (
        format_hex_argb(0.18, LIGHT_TEXT_RGB)
        if is_dark_glass
        else format_hex_argb(0.22, DARK_TEXT_RGB)
    )
    field_hex = _resolve_field_bg(text_rgb, bg_rgb, backdrop_rgb, opacity)
    accent_rgb = _resolve_accent_color(
        accent_color,
        seed_rgb if mode == "custom" else bg_rgb,
        is_dark_glass,
        accent_low_color,
    )

    return {
        "dockBgColor": format_hex_rgb(bg_rgb),
        "dockTextColor": format_hex_rgb(text_rgb),
        "dockMutedTextColor": format_hex_rgb(muted_rgb),
        "dockBorderColor": border_hex,
        "dockFieldBgColor": field_hex,
        "dockAccentColor": format_hex_rgb(accent_rgb),
        "adjusted": adjusted,
    }
