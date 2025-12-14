"""
Variable Font Module
Handles variable font instantiation to extract specific weight instances.
"""
from pathlib import Path
from typing import Optional, Dict, List, Tuple
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.designspaceLib import AxisDescriptor


def is_variable_font(font: TTFont) -> bool:
    """
    Check if a font is a variable font.

    Args:
        font: TTFont object

    Returns:
        True if the font has variation axes
    """
    return "fvar" in font


def get_variation_axes(font: TTFont) -> List[Dict]:
    """
    Get information about variation axes in a variable font.

    Args:
        font: TTFont object

    Returns:
        List of axis information dictionaries
    """
    if not is_variable_font(font):
        return []

    fvar = font["fvar"]
    axes = []

    for axis in fvar.axes:
        axes.append({
            "tag": axis.axisTag,
            "name": axis.axisNameID,
            "min": axis.minValue,
            "default": axis.defaultValue,
            "max": axis.maxValue,
        })

    return axes


def get_named_instances(font: TTFont) -> List[Dict]:
    """
    Get predefined named instances from a variable font.

    Args:
        font: TTFont object

    Returns:
        List of named instance dictionaries
    """
    if not is_variable_font(font):
        return []

    fvar = font["fvar"]
    name_table = font["name"]
    instances = []

    for instance in fvar.instances:
        name = name_table.getDebugName(instance.subfamilyNameID)
        instances.append({
            "name": name,
            "coordinates": dict(instance.coordinates),
        })

    return instances


def instantiate_weight(
    font: TTFont,
    weight: int,
    output_path: Optional[str] = None
) -> TTFont:
    """
    Create a static font instance from a variable font at a specific weight.

    Args:
        font: Variable TTFont object
        weight: Weight value (100-900)
        output_path: Optional path to save the instantiated font

    Returns:
        Static TTFont instance

    Raises:
        ValueError: If font is not variable or doesn't have weight axis
    """
    if not is_variable_font(font):
        raise ValueError("Font is not a variable font")

    axes = get_variation_axes(font)
    weight_axis = next((a for a in axes if a["tag"] == "wght"), None)

    if not weight_axis:
        raise ValueError("Font does not have a weight (wght) axis")

    # Convert to float to handle any type issues
    min_weight = float(weight_axis["min"])
    max_weight = float(weight_axis["max"])
    target_weight = float(weight)

    # Clamp weight to valid range
    clamped_weight = max(min_weight, min(max_weight, target_weight))

    # Create instance with specified weight
    instance = instantiateVariableFont(
        font,
        {"wght": clamped_weight},
        inplace=False
    )

    if output_path:
        instance.save(output_path)

    return instance


def instantiate_all_weights(
    font_path: str,
    weights: List[Tuple[str, int]],
    output_dir: str,
    font_index: int = 0
) -> List[str]:
    """
    Create multiple static font instances from a variable font.

    Args:
        font_path: Path to variable font file
        weights: List of (name, weight_value) tuples
        output_dir: Directory to save instances
        font_index: Font index for TTC files

    Returns:
        List of output file paths
    """
    font_path = Path(font_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Load font
    if font_path.suffix.lower() == ".ttc":
        font = TTFont(str(font_path), fontNumber=font_index)
    else:
        font = TTFont(str(font_path))

    if not is_variable_font(font):
        raise ValueError(f"{font_path} is not a variable font")

    outputs = []
    base_name = font_path.stem

    for name, weight in weights:
        output_path = output_dir / f"{base_name}-{name}.ttf"
        instantiate_weight(font, weight, str(output_path))
        outputs.append(str(output_path))

    return outputs


# Standard weight mappings for Microsoft YaHei
YAHEI_WEIGHTS = [
    ("Light", 300),
    ("Regular", 400),
    ("Bold", 700),
]

# Standard weight mappings for Segoe UI
SEGOE_WEIGHTS = [
    ("Light", 300),
    ("Semilight", 350),
    ("Regular", 400),
    ("Semibold", 600),
    ("Bold", 700),
    ("Black", 900),
]


class VariableFontHandler:
    """Handles variable font operations."""

    def __init__(self, font_path: str, font_index: int = 0):
        """
        Initialize with a font file.

        Args:
            font_path: Path to font file
            font_index: Index for TTC files
        """
        self.font_path = Path(font_path)
        self.font_index = font_index
        self.font = self._load_font()
        self._is_variable = is_variable_font(self.font)

    def _load_font(self) -> TTFont:
        """Load the font file."""
        if self.font_path.suffix.lower() == ".ttc":
            return TTFont(str(self.font_path), fontNumber=self.font_index)
        return TTFont(str(self.font_path))

    @property
    def is_variable(self) -> bool:
        """Check if the font is variable."""
        return self._is_variable

    def get_axes(self) -> List[Dict]:
        """Get variation axes."""
        return get_variation_axes(self.font)

    def get_weight_range(self) -> Optional[Tuple[float, float, float]]:
        """
        Get weight axis range.

        Returns:
            (min, default, max) tuple or None if no weight axis
        """
        axes = self.get_axes()
        weight_axis = next((a for a in axes if a["tag"] == "wght"), None)
        if weight_axis:
            return (
                weight_axis["min"],
                weight_axis["default"],
                weight_axis["max"]
            )
        return None

    def get_instances(self) -> List[Dict]:
        """Get named instances."""
        return get_named_instances(self.font)

    def create_instance(
        self,
        weight: int,
        output_path: Optional[str] = None
    ) -> TTFont:
        """
        Create a static instance at specified weight.

        Args:
            weight: Weight value
            output_path: Optional output path

        Returns:
            Static TTFont instance
        """
        if not self._is_variable:
            # If not variable, just return a copy
            return TTFont(str(self.font_path))

        return instantiate_weight(self.font, weight, output_path)

    def create_standard_instances(
        self,
        output_dir: str,
        target: str = "yahei"
    ) -> List[str]:
        """
        Create standard weight instances for a target font.

        Args:
            output_dir: Directory to save instances
            target: "yahei" or "segoe"

        Returns:
            List of output file paths
        """
        weights = YAHEI_WEIGHTS if target == "yahei" else SEGOE_WEIGHTS
        return instantiate_all_weights(
            str(self.font_path),
            weights,
            output_dir,
            self.font_index
        )
