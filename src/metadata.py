"""
Metadata Module
Modifies font metadata to match target system fonts.
"""
from pathlib import Path
from typing import Optional
import yaml
from fontTools.ttLib import TTFont


# Name table IDs
NAME_IDS = {
    "copyright": 0,
    "family": 1,
    "subfamily": 2,
    "unique_id": 3,
    "full_name": 4,
    "version": 5,
    "postscript": 6,
    "trademark": 7,
    "manufacturer": 8,
    "designer": 9,
    "description": 10,
    "vendor_url": 11,
    "designer_url": 12,
    "license": 13,
    "license_url": 14,
    "typographic_family": 16,
    "typographic_subfamily": 17,
    "compatible_full": 18,
    "sample_text": 19,
    "postscript_cid": 20,
    "wws_family": 21,
    "wws_subfamily": 22,
}

# Platform and encoding IDs
PLATFORMS = {
    "unicode": (0, 3, 0),     # Platform 0, encoding 3, language 0
    "mac": (1, 0, 0),         # Platform 1, encoding 0, language 0 (English)
    "windows": (3, 1, 0x409), # Platform 3, encoding 1, language English-US
}


class MetadataModifier:
    """Modifies font metadata to match target system fonts."""

    def __init__(self, config_path: Optional[str] = None):
        """
        Initialize MetadataModifier.

        Args:
            config_path: Path to font_targets.yaml config file
        """
        if config_path is None:
            # Default config path
            config_path = Path(__file__).parent.parent / "config" / "font_targets.yaml"

        self.config_path = Path(config_path)
        self.config = self._load_config()

    def _load_config(self) -> dict:
        """Load font targets configuration."""
        if not self.config_path.exists():
            raise FileNotFoundError(f"Config file not found: {self.config_path}")

        with open(self.config_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)

    def get_target_names(self) -> list:
        """Get list of available target font names."""
        return list(self.config.keys())

    def get_target_info(self, target_name: str) -> dict:
        """Get configuration for a specific target font."""
        if target_name not in self.config:
            raise ValueError(f"Unknown target: {target_name}")
        return self.config[target_name]

    def apply_metadata(
        self,
        font: TTFont,
        target_name: str,
        weight_style: str = "Regular"
    ) -> TTFont:
        """
        Apply target font metadata to a font.

        Args:
            font: TTFont object to modify
            target_name: Target font identifier (e.g., "microsoft_yahei")
            weight_style: Weight/style variant (e.g., "Regular", "Bold")

        Returns:
            Modified TTFont object
        """
        target = self.get_target_info(target_name)

        # Modify name table
        self._modify_name_table(font, target, weight_style)

        # Modify OS/2 table
        self._modify_os2_table(font, target, weight_style)

        # Recalculate checksums
        self._recalculate_checksums(font)

        return font

    def _modify_name_table(self, font: TTFont, target: dict, weight_style: str):
        """Modify the name table to match target font."""
        name_table = font["name"]

        # Build full name with weight
        family_name = target.get("family_name", "Unknown")
        full_name = f"{family_name} {weight_style}" if weight_style != "Regular" else family_name
        postscript_name = target.get("postscript_name", family_name.replace(" ", ""))
        if weight_style != "Regular":
            postscript_name = f"{postscript_name}-{weight_style.replace(' ', '')}"

        # Name entries to set
        name_entries = {
            NAME_IDS["copyright"]: target.get("copyright", ""),
            NAME_IDS["family"]: target.get("legacy_family", family_name),
            NAME_IDS["subfamily"]: weight_style,
            NAME_IDS["unique_id"]: f"{target.get('version', 'Version 1.0')};{postscript_name}",
            NAME_IDS["full_name"]: full_name,
            NAME_IDS["version"]: target.get("version", "Version 1.0"),
            NAME_IDS["postscript"]: postscript_name,
            NAME_IDS["trademark"]: target.get("trademark", ""),
            NAME_IDS["typographic_family"]: family_name,
            NAME_IDS["typographic_subfamily"]: weight_style,
        }

        # Apply to all platforms
        for platform_name, (plat_id, enc_id, lang_id) in PLATFORMS.items():
            for name_id, value in name_entries.items():
                if value:  # Only set non-empty values
                    name_table.setName(
                        value,
                        name_id,
                        plat_id,
                        enc_id,
                        lang_id
                    )

    def _modify_os2_table(self, font: TTFont, target: dict, weight_style: str):
        """Modify the OS/2 table."""
        if "OS/2" not in font:
            return

        os2 = font["OS/2"]

        # Set weight class based on style
        weight_map = {
            "Thin": 100,
            "ExtraLight": 200,
            "Light": 300,
            "Semilight": 350,
            "Regular": 400,
            "Medium": 500,
            "Semibold": 600,
            "Bold": 700,
            "ExtraBold": 800,
            "Black": 900,
        }

        # Find weight from style name
        weight_value = 400  # Default to regular
        for name, value in weight_map.items():
            if name.lower() in weight_style.lower():
                weight_value = value
                break

        os2.usWeightClass = weight_value

        # Set italic flag if needed
        is_italic = "italic" in weight_style.lower()
        if is_italic:
            os2.fsSelection |= 0x0001  # Italic bit
        else:
            os2.fsSelection &= ~0x0001

        # Set bold flag
        is_bold = weight_value >= 700
        if is_bold:
            os2.fsSelection |= 0x0020  # Bold bit
        else:
            os2.fsSelection &= ~0x0020

        # For regular weight, set regular bit
        if weight_value == 400 and not is_italic:
            os2.fsSelection |= 0x0040  # Regular bit
        else:
            os2.fsSelection &= ~0x0040

        # Set vendor ID (Microsoft's vendor ID)
        os2.achVendID = "MSFT"

    def _recalculate_checksums(self, font: TTFont):
        """
        Recalculate font checksums.

        Note: fonttools handles checksum recalculation automatically on save,
        but we can force recalculation of the head table checksum adjustment.
        """
        if "head" in font:
            # Clear checksum adjustment - will be recalculated on save
            font["head"].checkSumAdjustment = 0


def apply_target_metadata(
    font: TTFont,
    target_name: str,
    weight_style: str = "Regular",
    config_path: Optional[str] = None
) -> TTFont:
    """
    Convenience function to apply target metadata.

    Args:
        font: TTFont object to modify
        target_name: Target font identifier
        weight_style: Weight/style variant
        config_path: Optional path to config file

    Returns:
        Modified TTFont object
    """
    modifier = MetadataModifier(config_path)
    return modifier.apply_metadata(font, target_name, weight_style)
