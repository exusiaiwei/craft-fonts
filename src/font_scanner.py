"""
Font Scanner Module
Scans directories for font files and extracts metadata.
"""
from pathlib import Path
from typing import List, Optional, Tuple
from fontTools.ttLib import TTFont
from fontTools.ttLib.ttCollection import TTCollection


# Supported font file extensions
FONT_EXTENSIONS = {".ttf", ".otf", ".ttc", ".otc"}


class FontScanner:
    """Scans and analyzes font files."""

    def __init__(self, search_dirs: List[str] = None):
        """
        Initialize FontScanner.

        Args:
            search_dirs: List of directories to scan for fonts
        """
        if search_dirs is None:
            # Default to input directory
            search_dirs = [str(Path(__file__).parent.parent / "input")]

        self.search_dirs = [Path(d) for d in search_dirs]

    def scan(self) -> List[dict]:
        """
        Scan all configured directories for font files.

        Returns:
            List of font information dictionaries
        """
        fonts = []

        for search_dir in self.search_dirs:
            if not search_dir.exists():
                continue

            for font_path in search_dir.rglob("*"):
                if font_path.suffix.lower() in FONT_EXTENSIONS:
                    try:
                        font_info = self.analyze_font(str(font_path))
                        fonts.extend(font_info)
                    except Exception as e:
                        # Skip problematic fonts
                        print(f"Warning: Could not analyze {font_path}: {e}")

        return fonts

    def analyze_font(self, font_path: str) -> List[dict]:
        """
        Analyze a font file and extract metadata.

        Args:
            font_path: Path to font file

        Returns:
            List of font info dicts (multiple for TTC files)
        """
        font_path = Path(font_path)
        results = []

        if font_path.suffix.lower() in {".ttc", ".otc"}:
            # Handle font collections
            try:
                ttc = TTCollection(str(font_path))
                for i, font in enumerate(ttc.fonts):
                    info = self._extract_font_info(font, font_path, i)
                    results.append(info)
            except Exception:
                # Fallback: try loading as single font
                font = TTFont(str(font_path), fontNumber=0)
                info = self._extract_font_info(font, font_path, 0)
                results.append(info)
        else:
            # Single font file
            font = TTFont(str(font_path))
            info = self._extract_font_info(font, font_path, None)
            results.append(info)

        return results

    def _extract_font_info(
        self,
        font: TTFont,
        path: Path,
        index: Optional[int]
    ) -> dict:
        """Extract metadata from a TTFont object."""
        name_table = font.get("name")
        os2_table = font.get("OS/2")

        # Get name table entries
        family = self._get_name(name_table, 1) or "Unknown"
        subfamily = self._get_name(name_table, 2) or "Regular"
        full_name = self._get_name(name_table, 4) or family
        version = self._get_name(name_table, 5) or ""

        # Typographic names (preferred)
        typo_family = self._get_name(name_table, 16)
        typo_subfamily = self._get_name(name_table, 17)

        if typo_family:
            family = typo_family
        if typo_subfamily:
            subfamily = typo_subfamily

        info = {
            "path": str(path),
            "filename": path.name,
            "index": index,
            "family": family,
            "subfamily": subfamily,
            "full_name": full_name,
            "version": version,
            "is_collection": index is not None,
        }

        # Add weight and style info
        if os2_table:
            info["weight_class"] = os2_table.usWeightClass
            # Detect italic from OS/2 fsSelection bit
            is_italic_os2 = bool(os2_table.fsSelection & 0x0001)
            # Also check subfamily name for "Italic" or "Oblique"
            is_italic_name = "italic" in subfamily.lower() or "oblique" in subfamily.lower()
            info["is_italic"] = is_italic_os2 or is_italic_name
            info["is_bold"] = os2_table.usWeightClass >= 700
        else:
            # Fallback: check subfamily name
            info["is_italic"] = "italic" in subfamily.lower() or "oblique" in subfamily.lower()

        # Estimate if it's primarily CJK or Latin
        info["primary_script"] = self._detect_primary_script(font)

        # Check if variable font
        info["is_variable"] = "fvar" in font
        if info["is_variable"]:
            fvar = font["fvar"]
            # Get weight axis range if present
            for axis in fvar.axes:
                if axis.axisTag == "wght":
                    info["weight_range"] = (
                        int(axis.minValue),
                        int(axis.defaultValue),
                        int(axis.maxValue)
                    )
                    break

        return info

    def _get_name(self, name_table, name_id: int) -> Optional[str]:
        """Get a name table entry."""
        if name_table is None:
            return None

        # Try Windows platform first (3, 1, 0x409)
        name = name_table.getDebugName(name_id)
        return name

    def _detect_primary_script(self, font: TTFont) -> str:
        """
        Detect if font is primarily CJK or Latin.

        Returns:
            "cjk", "latin", or "mixed"
        """
        cmap = font.getBestCmap()
        if not cmap:
            return "unknown"

        cjk_count = 0
        latin_count = 0

        for codepoint in cmap.keys():
            if 0x4E00 <= codepoint <= 0x9FFF:  # CJK Unified
                cjk_count += 1
            elif 0x0020 <= codepoint <= 0x007F:  # Basic Latin
                latin_count += 1

        # If more than 1000 CJK characters, it's primarily CJK
        if cjk_count > 1000:
            return "cjk"
        elif latin_count > 50 and cjk_count < 100:
            return "latin"
        else:
            return "mixed"

    def get_font_display_name(self, font_info: dict) -> str:
        """
        Get a display-friendly name for a font.

        Args:
            font_info: Font information dictionary

        Returns:
            Display name string
        """
        name = font_info["family"]
        if font_info["subfamily"] and font_info["subfamily"] != "Regular":
            name = f"{name} {font_info['subfamily']}"

        # Add variable font indicator
        if font_info.get("is_variable"):
            weight_range = font_info.get("weight_range", (100, 400, 900))
            name = f"{name} [VF {weight_range[0]}-{weight_range[2]}]"

        if font_info.get("is_collection"):
            name = f"{name} (#{font_info['index']} in {font_info['filename']})"
        else:
            name = f"{name} ({font_info['filename']})"

        return name

    def filter_by_script(
        self,
        fonts: List[dict],
        script: str
    ) -> List[dict]:
        """
        Filter fonts by primary script.

        Args:
            fonts: List of font info dicts
            script: "cjk", "latin", or "mixed"

        Returns:
            Filtered list of fonts
        """
        return [f for f in fonts if f.get("primary_script") == script]

    def filter_by_weight(
        self,
        fonts: List[dict],
        weight_class: int,
        tolerance: int = 50
    ) -> List[dict]:
        """
        Filter fonts by weight class.

        Args:
            fonts: List of font info dicts
            weight_class: Target weight (100-900)
            tolerance: Allowed deviation from target

        Returns:
            Filtered list of fonts
        """
        return [
            f for f in fonts
            if abs(f.get("weight_class", 400) - weight_class) <= tolerance
        ]

    def group_by_family(self, fonts: List[dict]) -> dict:
        """
        Group fonts by their family name.

        Args:
            fonts: List of font info dicts

        Returns:
            Dictionary mapping family name to list of fonts in that family
        """
        families = {}
        for font in fonts:
            family = font.get("family", "Unknown")
            if family not in families:
                families[family] = {
                    "fonts": [],
                    "is_variable": False,
                    "weights": set(),
                    "primary_script": None,
                }
            families[family]["fonts"].append(font)
            families[family]["weights"].add(font.get("weight_class", 400))

            # Mark as variable if any font in family is variable
            if font.get("is_variable"):
                families[family]["is_variable"] = True
                if font.get("weight_range"):
                    families[family]["weight_range"] = font["weight_range"]

            # Track primary script
            script = font.get("primary_script")
            if script and script != "unknown":
                families[family]["primary_script"] = script

        return families

    def find_matching_weight(
        self,
        family_info: dict,
        target_weight: int,
        tolerance: int = 100
    ) -> Optional[dict]:
        """
        Find the best matching font for a target weight within a family.

        Args:
            family_info: Family info dict from group_by_family
            target_weight: Target weight to match
            tolerance: Maximum weight difference to consider

        Returns:
            Best matching font dict or None
        """
        fonts = family_info.get("fonts", [])

        # If family is variable, return any font (it can produce any weight)
        if family_info.get("is_variable"):
            for font in fonts:
                if font.get("is_variable"):
                    return font

        # Find closest static weight
        best_match = None
        best_diff = float("inf")

        for font in fonts:
            # Skip italic fonts - we only want upright/roman styles
            if font.get("is_italic"):
                continue

            weight = font.get("weight_class", 400)
            diff = abs(weight - target_weight)

            if diff < best_diff and diff <= tolerance:
                best_diff = diff
                best_match = font

        return best_match

    def get_family_display_name(self, family_name: str, family_info: dict) -> str:
        """
        Get a display-friendly name for a font family.

        Args:
            family_name: Family name
            family_info: Family info dict

        Returns:
            Display name string
        """
        weights = sorted(family_info.get("weights", [400]))
        script = family_info.get("primary_script", "unknown")

        if family_info.get("is_variable"):
            weight_range = family_info.get("weight_range", (100, 400, 900))
            weight_str = f"VF {weight_range[0]}-{weight_range[2]}"
        else:
            weight_str = ", ".join(str(w) for w in weights[:5])
            if len(weights) > 5:
                weight_str += f", +{len(weights)-5} more"

        script_label = {
            "cjk": "中日韩",
            "latin": "西文",
            "mixed": "混合",
        }.get(script, "")

        return f"{family_name} [{script_label}] ({weight_str})"


def scan_fonts(directories: List[str] = None) -> List[dict]:
    """
    Convenience function to scan fonts.

    Args:
        directories: List of directories to scan

    Returns:
        List of font information dictionaries
    """
    scanner = FontScanner(directories)
    return scanner.scan()
