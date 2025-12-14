"""
Font Merger Module
Merges English and Chinese fonts while preserving hinting.
"""
from pathlib import Path
from typing import Optional, Set
from fontTools.ttLib import TTFont
import copy


# Unicode ranges for character classification
UNICODE_RANGES = {
    "ascii": (0x0000, 0x007F),           # Basic ASCII
    "latin_extended": (0x0080, 0x024F),   # Latin Extended A & B
    "latin_additional": (0x1E00, 0x1EFF), # Latin Extended Additional
    "punctuation": (0x2000, 0x206F),      # General Punctuation
    "cjk_unified": (0x4E00, 0x9FFF),      # CJK Unified Ideographs
    "cjk_ext_a": (0x3400, 0x4DBF),        # CJK Extension A
    "cjk_ext_b": (0x20000, 0x2A6DF),      # CJK Extension B
    "cjk_symbols": (0x3000, 0x303F),      # CJK Symbols and Punctuation
    "cjk_compat": (0xF900, 0xFAFF),       # CJK Compatibility Ideographs
    "bopomofo": (0x3100, 0x312F),         # Bopomofo
    "hiragana": (0x3040, 0x309F),         # Hiragana
    "katakana": (0x30A0, 0x30FF),         # Katakana
    "hangul": (0xAC00, 0xD7AF),           # Hangul Syllables
}


def is_cjk_codepoint(codepoint: int) -> bool:
    """Check if a codepoint belongs to CJK ranges."""
    cjk_ranges = [
        UNICODE_RANGES["cjk_unified"],
        UNICODE_RANGES["cjk_ext_a"],
        UNICODE_RANGES["cjk_ext_b"],
        UNICODE_RANGES["cjk_symbols"],
        UNICODE_RANGES["cjk_compat"],
        UNICODE_RANGES["bopomofo"],
        UNICODE_RANGES["hiragana"],
        UNICODE_RANGES["katakana"],
        UNICODE_RANGES["hangul"],
    ]
    return any(start <= codepoint <= end for start, end in cjk_ranges)


def is_latin_codepoint(codepoint: int) -> bool:
    """Check if a codepoint belongs to Latin ranges."""
    latin_ranges = [
        UNICODE_RANGES["ascii"],
        UNICODE_RANGES["latin_extended"],
        UNICODE_RANGES["latin_additional"],
    ]
    return any(start <= codepoint <= end for start, end in latin_ranges)


class FontMerger:
    """Merges English and Chinese fonts."""

    def __init__(
        self,
        en_font_path: str,
        cn_font_path: str,
        en_font_index: int = 0,
        cn_font_index: int = 0
    ):
        """
        Initialize FontMerger.

        Args:
            en_font_path: Path to English font file
            cn_font_path: Path to Chinese font file
            en_font_index: Font index for TTC files (default 0)
            cn_font_index: Font index for TTC files (default 0)
        """
        self.en_font_path = Path(en_font_path)
        self.cn_font_path = Path(cn_font_path)
        self.en_font_index = en_font_index
        self.cn_font_index = cn_font_index

        # Load fonts
        self.en_font = self._load_font(self.en_font_path, en_font_index)
        self.cn_font = self._load_font(self.cn_font_path, cn_font_index)

    def _load_font(self, path: Path, font_index: int = 0) -> TTFont:
        """Load a font file, handling TTC collections."""
        if path.suffix.lower() in (".ttc", ".otc"):
            return TTFont(str(path), fontNumber=font_index)
        return TTFont(str(path))

    def _get_cmap(self, font: TTFont) -> dict:
        """Get unicode to glyph name mapping from font."""
        cmap = font.getBestCmap()
        if cmap is None:
            raise ValueError("Font does not have a valid cmap table")
        return cmap

    def merge(self, adjust_metrics: bool = True) -> TTFont:
        """
        Merge English and Chinese fonts.

        Simple strategy: Use English font as base (with Latin glyphs).
        The Chinese characters will be added to cmap but reference glyphs
        in the Chinese font. This is a simplified merge that works
        for creating replacement fonts.

        Args:
            adjust_metrics: Whether to adjust vertical metrics

        Returns:
            Merged TTFont object (based on English font)
        """
        # Create a copy of English font as base
        merged = copy.deepcopy(self.en_font)

        # Get character mappings
        en_cmap = self._get_cmap(self.en_font)
        cn_cmap = self._get_cmap(self.cn_font)

        # Get glyph names we need to copy from Chinese font
        cn_glyphs_needed = set()
        for codepoint, glyph_name in cn_cmap.items():
            if is_cjk_codepoint(codepoint):
                if codepoint not in en_cmap:
                    cn_glyphs_needed.add((codepoint, glyph_name))

        # Copy CJK glyphs from Chinese font
        if cn_glyphs_needed:
            self._copy_cjk_glyphs(merged, cn_glyphs_needed)

        # Adjust metrics if requested
        if adjust_metrics:
            self._adjust_metrics(merged)

        return merged

    def _copy_cjk_glyphs(self, target: TTFont, glyphs: Set[tuple]):
        """Copy CJK glyphs from Chinese font to target, including dependencies."""
        # Get glyph order and extend it
        glyph_order = list(target.getGlyphOrder())
        existing_glyphs = set(glyph_order)

        # Copy glyf table entries (for TrueType fonts)
        if "glyf" not in self.cn_font or "glyf" not in target:
            return

        cn_glyf = self.cn_font["glyf"]
        target_glyf = target["glyf"]
        cn_hmtx = self.cn_font.get("hmtx")
        target_hmtx = target.get("hmtx")

        # Collect all glyphs we need to copy, including dependencies
        glyphs_to_copy = {}  # glyph_name -> new_name mapping
        cmap_updates = {}

        def add_glyph_and_deps(glyph_name: str, codepoint: int = None) -> str:
            """Recursively add a glyph and its dependencies."""
            if glyph_name in glyphs_to_copy:
                return glyphs_to_copy[glyph_name]

            if glyph_name not in cn_glyf:
                return None

            # Generate unique name if collision
            new_name = glyph_name
            if glyph_name in existing_glyphs or glyph_name in glyphs_to_copy.values():
                if codepoint:
                    new_name = f"cjk_{codepoint:04X}"
                else:
                    new_name = f"cjk_{glyph_name}"

            # Check if new name also exists
            counter = 0
            base_name = new_name
            while new_name in existing_glyphs or new_name in glyphs_to_copy.values():
                counter += 1
                new_name = f"{base_name}_{counter}"

            glyphs_to_copy[glyph_name] = new_name

            # Check for composite glyph dependencies
            src_glyph = cn_glyf[glyph_name]
            if hasattr(src_glyph, 'isComposite') and src_glyph.isComposite():
                # Get component glyph names and add them
                if hasattr(src_glyph, 'components'):
                    for component in src_glyph.components:
                        if hasattr(component, 'glyphName'):
                            dep_name = component.glyphName
                            # Recursively add dependency
                            add_glyph_and_deps(dep_name)

            return new_name

        # First pass: collect all glyphs and their dependencies
        for codepoint, glyph_name in glyphs:
            new_name = add_glyph_and_deps(glyph_name, codepoint)
            if new_name and codepoint:
                cmap_updates[codepoint] = new_name

        if not glyphs_to_copy:
            return

        # Update glyph order FIRST before copying glyphs
        new_glyph_names = list(glyphs_to_copy.values())
        glyph_order.extend(new_glyph_names)
        target.setGlyphOrder(glyph_order)

        # Second pass: copy glyph data
        for src_name, dst_name in glyphs_to_copy.items():
            try:
                # Copy glyph data
                src_glyph = cn_glyf[src_name]
                copied_glyph = copy.deepcopy(src_glyph)

                # Update component references in composite glyphs
                if hasattr(copied_glyph, 'isComposite') and copied_glyph.isComposite():
                    if hasattr(copied_glyph, 'components'):
                        for component in copied_glyph.components:
                            if hasattr(component, 'glyphName'):
                                old_name = component.glyphName
                                if old_name in glyphs_to_copy:
                                    component.glyphName = glyphs_to_copy[old_name]

                target_glyf[dst_name] = copied_glyph

                # Copy metrics
                if cn_hmtx and target_hmtx and src_name in cn_hmtx.metrics:
                    target_hmtx.metrics[dst_name] = cn_hmtx.metrics[src_name]
            except Exception:
                # Skip problematic glyphs silently
                pass

        # Update cmap
        if cmap_updates:
            cmap_table = target["cmap"]
            for subtable in cmap_table.tables:
                if subtable.isUnicode():
                    # Format 4 only supports BMP (0-65535)
                    # Format 12 supports full Unicode
                    if subtable.format == 4:
                        # Filter to BMP only
                        bmp_updates = {k: v for k, v in cmap_updates.items() if k <= 0xFFFF}
                        subtable.cmap.update(bmp_updates)
                    else:
                        subtable.cmap.update(cmap_updates)

    def _adjust_metrics(self, font: TTFont):
        """
        Adjust vertical metrics to align English and Chinese glyphs.
        """
        en_os2 = self.en_font.get("OS/2")
        cn_os2 = self.cn_font.get("OS/2")

        if not en_os2 or not cn_os2:
            return

        merged_os2 = font.get("OS/2")
        if not merged_os2:
            return

        # Typographic ascender/descender
        merged_os2.sTypoAscender = max(en_os2.sTypoAscender, cn_os2.sTypoAscender)
        merged_os2.sTypoDescender = min(en_os2.sTypoDescender, cn_os2.sTypoDescender)

        # Win ascent/descent
        merged_os2.usWinAscent = max(en_os2.usWinAscent, cn_os2.usWinAscent)
        merged_os2.usWinDescent = max(en_os2.usWinDescent, cn_os2.usWinDescent)

        # hhea table metrics
        if "hhea" in font:
            en_hhea = self.en_font.get("hhea")
            cn_hhea = self.cn_font.get("hhea")

            if en_hhea and cn_hhea:
                merged_hhea = font["hhea"]
                merged_hhea.ascent = max(en_hhea.ascent, cn_hhea.ascent)
                merged_hhea.descent = min(en_hhea.descent, cn_hhea.descent)


def merge_fonts(
    en_font_path: str,
    cn_font_path: str,
    output_path: Optional[str] = None,
    en_font_index: int = 0,
    cn_font_index: int = 0
) -> TTFont:
    """
    Convenience function to merge fonts.

    Args:
        en_font_path: Path to English font
        cn_font_path: Path to Chinese font
        output_path: Optional path to save merged font
        en_font_index: Index for TTC (default 0)
        cn_font_index: Index for TTC (default 0)

    Returns:
        Merged TTFont object
    """
    merger = FontMerger(
        en_font_path,
        cn_font_path,
        en_font_index,
        cn_font_index
    )
    merged = merger.merge()

    if output_path:
        merged.save(output_path)

    return merged
