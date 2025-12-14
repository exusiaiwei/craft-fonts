"""
TTC Builder Module
Builds TrueType Collection (TTC) files from multiple fonts.
"""
from pathlib import Path
from typing import List, Union
from fontTools.ttLib import TTFont
from fontTools.ttLib.ttCollection import TTCollection


class TTCBuilder:
    """Builds TrueType Collection (TTC) files."""

    def __init__(self):
        """Initialize TTCBuilder."""
        self.fonts: List[TTFont] = []

    def add_font(self, font: Union[TTFont, str, Path]) -> "TTCBuilder":
        """
        Add a font to the collection.

        Args:
            font: TTFont object or path to font file

        Returns:
            Self for method chaining
        """
        if isinstance(font, (str, Path)):
            font = TTFont(str(font))

        self.fonts.append(font)
        return self

    def add_fonts(self, fonts: List[Union[TTFont, str, Path]]) -> "TTCBuilder":
        """
        Add multiple fonts to the collection.

        Args:
            fonts: List of TTFont objects or paths

        Returns:
            Self for method chaining
        """
        for font in fonts:
            self.add_font(font)
        return self

    def clear(self):
        """Clear all fonts from the builder."""
        self.fonts = []

    def build(self, output_path: str, share_tables: bool = True) -> str:
        """
        Build TTC file from added fonts.

        Args:
            output_path: Path to save the TTC file
            share_tables: Whether to share common tables between fonts
                          (reduces file size but some tools may have issues)

        Returns:
            Path to the created TTC file
        """
        if not self.fonts:
            raise ValueError("No fonts added to builder")

        output_path = Path(output_path)

        # Create TTC collection
        ttc = TTCollection()

        for font in self.fonts:
            ttc.fonts.append(font)

        # Save TTC
        ttc.save(str(output_path))

        return str(output_path)

    @staticmethod
    def extract_from_ttc(
        ttc_path: str,
        output_dir: str,
        indices: List[int] = None
    ) -> List[str]:
        """
        Extract individual fonts from a TTC file.

        Args:
            ttc_path: Path to TTC file
            output_dir: Directory to save extracted fonts
            indices: Specific font indices to extract (None = all)

        Returns:
            List of paths to extracted font files
        """
        ttc_path = Path(ttc_path)
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        ttc = TTCollection(str(ttc_path))

        if indices is None:
            indices = range(len(ttc.fonts))

        extracted = []
        for i in indices:
            if i >= len(ttc.fonts):
                continue

            font = ttc.fonts[i]

            # Get font name for filename
            name_table = font["name"]
            font_name = name_table.getDebugName(4) or f"font_{i}"
            # Sanitize filename
            font_name = "".join(c for c in font_name if c.isalnum() or c in " -_")

            output_path = output_dir / f"{font_name}.ttf"
            font.save(str(output_path))
            extracted.append(str(output_path))

        return extracted

    @staticmethod
    def get_ttc_info(ttc_path: str) -> List[dict]:
        """
        Get information about fonts in a TTC file.

        Args:
            ttc_path: Path to TTC file

        Returns:
            List of dictionaries with font information
        """
        ttc = TTCollection(str(ttc_path))

        info = []
        for i, font in enumerate(ttc.fonts):
            name_table = font["name"]
            font_info = {
                "index": i,
                "family": name_table.getDebugName(1),
                "subfamily": name_table.getDebugName(2),
                "full_name": name_table.getDebugName(4),
                "version": name_table.getDebugName(5),
            }

            # Add weight info from OS/2
            if "OS/2" in font:
                os2 = font["OS/2"]
                font_info["weight_class"] = os2.usWeightClass

            info.append(font_info)

        return info


def build_ttc(fonts: List[Union[TTFont, str, Path]], output_path: str) -> str:
    """
    Convenience function to build a TTC file.

    Args:
        fonts: List of TTFont objects or paths to font files
        output_path: Path to save the TTC file

    Returns:
        Path to the created TTC file
    """
    builder = TTCBuilder()
    builder.add_fonts(fonts)
    return builder.build(output_path)
