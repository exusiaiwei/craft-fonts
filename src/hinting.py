"""
Hinting Module
Handles font hinting preservation and optional autohinting.
"""
import subprocess
import shutil
from pathlib import Path
from typing import Optional
from fontTools.ttLib import TTFont


class HintingProcessor:
    """Handles font hinting operations."""

    def __init__(self):
        """Initialize HintingProcessor."""
        self.ttfautohint_path = self._find_ttfautohint()

    def _find_ttfautohint(self) -> Optional[str]:
        """Find ttfautohint executable."""
        # Check if ttfautohint is in PATH
        ttfautohint = shutil.which("ttfautohint")
        if ttfautohint:
            return ttfautohint

        # Check common locations on Windows
        common_paths = [
            r"C:\Program Files\ttfautohint\ttfautohint.exe",
            r"C:\Program Files (x86)\ttfautohint\ttfautohint.exe",
        ]

        for path in common_paths:
            if Path(path).exists():
                return path

        return None

    def has_autohint_support(self) -> bool:
        """Check if ttfautohint is available."""
        return self.ttfautohint_path is not None

    def preserve_hinting(self, font: TTFont) -> TTFont:
        """
        Preserve existing hinting in font.

        This is essentially a no-op since hinting is preserved by default
        when copying glyphs with fonttools. This method exists for API
        consistency and potential future enhancements.

        Args:
            font: TTFont object

        Returns:
            Same TTFont object (unmodified)
        """
        # Hinting data is stored in:
        # - glyf table: instructions per glyph
        # - fpgm table: font program (global functions)
        # - prep table: CVT program (preprocessing)
        # - cvt table: control value table
        # - gasp table: grid-fitting and scan-conversion procedure

        # All these tables are preserved when we copy fonts with fonttools
        return font

    def apply_autohint(
        self,
        input_path: str,
        output_path: Optional[str] = None,
        **options
    ) -> str:
        """
        Apply ttfautohint to generate new hinting.

        Args:
            input_path: Path to input font file
            output_path: Path to output file (defaults to overwriting input)
            **options: Additional ttfautohint options

        Returns:
            Path to output file

        Raises:
            RuntimeError: If ttfautohint is not available or fails
        """
        if not self.ttfautohint_path:
            raise RuntimeError(
                "ttfautohint not found. Please install it from:\n"
                "https://freetype.org/ttfautohint/"
            )

        input_path = Path(input_path)
        if output_path is None:
            output_path = input_path.with_suffix(".hinted" + input_path.suffix)
        output_path = Path(output_path)

        # Build command
        cmd = [
            self.ttfautohint_path,
            "--ignore-restrictions",  # Ignore font licensing restrictions
        ]

        # Add optional parameters
        if options.get("latin_fallback", True):
            cmd.append("--latin-fallback")

        if options.get("symbol", False):
            cmd.append("--symbol")

        hint_composites = options.get("hint_composites", True)
        if hint_composites:
            cmd.append("--composites")

        dehint = options.get("dehint", False)
        if dehint:
            cmd.append("--dehint")

        # Hinting range
        hinting_range_min = options.get("hinting_range_min", 8)
        hinting_range_max = options.get("hinting_range_max", 50)
        cmd.extend([
            f"--hinting-range-min={hinting_range_min}",
            f"--hinting-range-max={hinting_range_max}",
        ])

        # Add input and output
        cmd.extend([str(input_path), str(output_path)])

        try:
            result = subprocess.run(
                cmd,
                check=True,
                capture_output=True,
                text=True
            )
        except subprocess.CalledProcessError as e:
            raise RuntimeError(
                f"ttfautohint failed: {e.stderr}"
            )

        # If we want to replace the original file
        if options.get("replace_original", False) and output_path != input_path:
            output_path.replace(input_path)
            return str(input_path)

        return str(output_path)

    def strip_hinting(self, font: TTFont) -> TTFont:
        """
        Remove all hinting from a font.

        This can be useful when source fonts have conflicting hinting
        or when targeting high-DPI displays where hinting is less important.

        Args:
            font: TTFont object

        Returns:
            Modified TTFont object with hinting removed
        """
        # Remove hinting-related tables
        tables_to_remove = ["fpgm", "prep", "cvt "]
        for table in tables_to_remove:
            if table in font:
                del font[table]

        # Remove per-glyph instructions from glyf table
        if "glyf" in font:
            glyf = font["glyf"]
            for glyph_name in glyf.keys():
                glyph = glyf[glyph_name]
                if hasattr(glyph, "program"):
                    glyph.program = None

        return font

    def get_hinting_info(self, font: TTFont) -> dict:
        """
        Get information about hinting in a font.

        Args:
            font: TTFont object

        Returns:
            Dictionary with hinting information
        """
        info = {
            "has_fpgm": "fpgm" in font,
            "has_prep": "prep" in font,
            "has_cvt": "cvt " in font,
            "has_gasp": "gasp" in font,
            "glyph_instructions": 0,
        }

        # Count glyphs with instructions
        if "glyf" in font:
            glyf = font["glyf"]
            for glyph_name in glyf.keys():
                glyph = glyf[glyph_name]
                if hasattr(glyph, "program") and glyph.program:
                    info["glyph_instructions"] += 1

        # Get gasp table info
        if "gasp" in font:
            gasp = font["gasp"]
            info["gasp_ranges"] = gasp.gaspRange

        return info


def process_hinting(
    font: TTFont,
    strategy: str = "preserve",
    **options
) -> TTFont:
    """
    Convenience function to process hinting.

    Args:
        font: TTFont object
        strategy: One of "preserve", "strip", "autohint"
        **options: Additional options passed to the processor

    Returns:
        Processed TTFont object
    """
    processor = HintingProcessor()

    if strategy == "preserve":
        return processor.preserve_hinting(font)
    elif strategy == "strip":
        return processor.strip_hinting(font)
    elif strategy == "autohint":
        # For autohinting, we need to save, process, and reload
        raise NotImplementedError(
            "Autohinting requires file-based processing. "
            "Use HintingProcessor.apply_autohint() with file paths."
        )
    else:
        raise ValueError(f"Unknown hinting strategy: {strategy}")
