"""
Craft-Fonts: Windows System Font Replacement Tool
Interactive CLI for generating replacement fonts.
"""
import sys
from pathlib import Path
from typing import Optional, List

import questionary
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn

from .font_scanner import FontScanner, scan_fonts
from .font_merger import FontMerger, merge_fonts
from .metadata import MetadataModifier, apply_target_metadata
from .hinting import HintingProcessor, process_hinting
from .ttc_builder import TTCBuilder, build_ttc
from .variable_font import VariableFontHandler, is_variable_font


console = Console()

# Available target fonts
TARGETS = {
    "microsoft_yahei": "微软雅黑 (Microsoft YaHei)",
    "microsoft_yahei_ui": "微软雅黑 UI (Microsoft YaHei UI)",
    "segoe_ui": "Segoe UI",
    "segoe_ui_variable": "Segoe UI Variable (Windows 11)",
    "custom": "自定义字体（自定义名称和信息）",
}

# Target font weight requirements
TARGET_WEIGHTS = {
    "microsoft_yahei": [
        ("Light", 300, "msyhl.ttc"),
        ("Regular", 400, "msyh.ttc"),
        ("Bold", 700, "msyhbd.ttc"),
    ],
    "microsoft_yahei_ui": [
        ("Regular", 400, "msyhui.ttc"),
        ("Bold", 700, "msyhuibd.ttc"),
    ],
    "segoe_ui": [
        ("Light", 300, "segoeuil.ttf"),
        ("Semilight", 350, "segoeuisl.ttf"),
        ("Regular", 400, "segoeui.ttf"),
        ("Semibold", 600, "seguisb.ttf"),
        ("Bold", 700, "segoeuib.ttf"),
        ("Black", 900, "seguibl.ttf"),
    ],
    "segoe_ui_variable": [
        ("Variable", 400, "SegUIVar.ttf"),
    ],
}

# Weight options
WEIGHT_OPTIONS = [
    ("Regular (400)", "Regular", 400),
    ("Bold (700)", "Bold", 700),
    ("Light (300)", "Light", 300),
    ("Medium (500)", "Medium", 500),
    ("Semibold (600)", "Semibold", 600),
]

# Weight style to numeric weight mapping
weight_style_to_weight = {
    "Thin": 100,
    "ExtraLight": 200,
    "Light": 300,
    "Regular": 400,
    "Medium": 500,
    "Semibold": 600,
    "Bold": 700,
    "ExtraBold": 800,
    "Black": 900,
}


class CraftFontsApp:
    """Main application class."""

    def __init__(self):
        """Initialize the application."""
        self.project_root = Path(__file__).parent.parent
        self.input_dir = self.project_root / "input"
        self.output_dir = self.project_root / "output"
        self.config_dir = self.project_root / "config"

        # Ensure directories exist
        self.input_dir.mkdir(exist_ok=True)
        self.output_dir.mkdir(exist_ok=True)

        # Initialize components
        self.scanner = FontScanner([str(self.input_dir)])
        self.metadata_modifier = MetadataModifier(
            str(self.config_dir / "font_targets.yaml")
        )
        self.hinting_processor = HintingProcessor()

        # Cache scanned fonts
        self._fonts_cache: Optional[List[dict]] = None

    def get_fonts(self, refresh: bool = False) -> List[dict]:
        """Get scanned fonts, using cache if available."""
        if self._fonts_cache is None or refresh:
            with console.status("[cyan]扫描字体文件..."):
                self._fonts_cache = self.scanner.scan()
        return self._fonts_cache

    def show_header(self):
        """Display application header."""
        console.print()
        console.print(Panel.fit(
            "[bold cyan]Craft-Fonts[/bold cyan]\n"
            "[dim]Windows 系统字体替换工具[/dim]",
            border_style="cyan"
        ))
        console.print()

    def show_main_menu(self) -> str:
        """Display main menu and get selection."""
        choices = [
            questionary.Choice("生成 微软雅黑 替换字体 (3个字重)", value="yahei"),
            questionary.Choice("生成 Segoe UI 替换字体 (6个字重)", value="segoe"),
            questionary.Choice("生成 Segoe UI Variable 替换字体 (Windows 11)", value="segoe_var"),
            questionary.Choice("生成全部系统字体", value="all"),
            questionary.Separator(),
            questionary.Choice("创建自定义字体（自定义名称）", value="custom"),
            questionary.Separator(),
            questionary.Choice("刷新字体列表", value="refresh"),
            questionary.Choice("查看可用字体", value="list"),
            questionary.Choice("退出", value="exit"),
        ]

        return questionary.select(
            "请选择操作:",
            choices=choices,
            style=questionary.Style([
                ("selected", "fg:cyan bold"),
                ("pointer", "fg:cyan bold"),
            ])
        ).ask()

    def select_font(
        self,
        fonts: List[dict],
        prompt: str,
        script_filter: Optional[str] = None
    ) -> Optional[dict]:
        """
        Display font selection menu.

        Args:
            fonts: List of font info dicts
            prompt: Prompt message
            script_filter: Filter by script ("cjk", "latin", or None)
        """
        if script_filter:
            filtered = self.scanner.filter_by_script(fonts, script_filter)
            if not filtered:
                # Fall back to all fonts if filter returns nothing
                filtered = fonts
        else:
            filtered = fonts

        if not filtered:
            console.print("[red]未找到可用字体[/red]")
            return None

        choices = []
        for font in filtered:
            display = self.scanner.get_font_display_name(font)
            script = font.get("primary_script", "unknown")
            weight = font.get("weight_class", 400)
            label = f"{display} [{script}, {weight}]"
            choices.append(questionary.Choice(label, value=font))

        choices.append(questionary.Separator())
        choices.append(questionary.Choice("返回", value=None))

        return questionary.select(
            prompt,
            choices=choices,
        ).ask()

    def select_font_family(
        self,
        fonts: List[dict],
        prompt: str,
        script_filter: Optional[str] = None
    ) -> Optional[tuple]:
        """
        Select a font family (not individual file).

        Args:
            fonts: List of font info dicts
            prompt: Prompt message
            script_filter: Filter by script ("cjk", "latin", or None)

        Returns:
            Tuple of (family_name, family_info) or None
        """
        if script_filter:
            filtered = self.scanner.filter_by_script(fonts, script_filter)
            if not filtered:
                filtered = fonts
        else:
            filtered = fonts

        if not filtered:
            console.print("[red]未找到可用字体[/red]")
            return None

        # Group by family
        families = self.scanner.group_by_family(filtered)

        if not families:
            console.print("[red]未找到可用字体家族[/red]")
            return None

        choices = []
        for family_name, family_info in sorted(families.items()):
            display = self.scanner.get_family_display_name(family_name, family_info)
            choices.append(questionary.Choice(display, value=(family_name, family_info)))

        choices.append(questionary.Separator())
        choices.append(questionary.Choice("返回", value=None))

        return questionary.select(
            prompt,
            choices=choices,
        ).ask()

    def select_variable_font_weight(
        self,
        font_info: dict,
        prompt: str
    ) -> Optional[int]:
        """
        Select weight from a variable font's weight range.

        Args:
            font_info: Font information dictionary
            prompt: Prompt message

        Returns:
            Selected weight value or None
        """
        weight_range = font_info.get("weight_range", (100, 400, 900))
        min_w, default_w, max_w = weight_range

        # Common weight options within the font's range
        common_weights = [
            ("Thin (100)", 100),
            ("ExtraLight (200)", 200),
            ("Light (300)", 300),
            ("Regular (400)", 400),
            ("Medium (500)", 500),
            ("Semibold (600)", 600),
            ("Bold (700)", 700),
            ("ExtraBold (800)", 800),
            ("Black (900)", 900),
        ]

        choices = []
        for label, weight in common_weights:
            if min_w <= weight <= max_w:
                if weight == default_w:
                    label = f"{label} [默认]"
                choices.append(questionary.Choice(label, value=weight))

        choices.append(questionary.Choice("自定义字重...", value="custom"))
        choices.append(questionary.Separator())
        choices.append(questionary.Choice("返回", value=None))

        result = questionary.select(
            f"{prompt} (范围: {min_w}-{max_w})",
            choices=choices,
        ).ask()

        if result == "custom":
            custom = questionary.text(
                f"输入字重值 ({min_w}-{max_w}):",
                validate=lambda x: x.isdigit() and min_w <= int(x) <= max_w
            ).ask()
            return int(custom) if custom else None

        return result

    def select_weight(self) -> Optional[tuple]:
        """Select font weight to generate."""
        choices = [
            questionary.Choice(label, value=(style, weight))
            for label, style, weight in WEIGHT_OPTIONS
        ]
        choices.append(questionary.Choice("全部字重", value="all"))
        choices.append(questionary.Separator())
        choices.append(questionary.Choice("返回", value=None))

        return questionary.select(
            "选择要生成的字重:",
            choices=choices,
        ).ask()

    def select_hinting_strategy(self) -> Optional[str]:
        """Select hinting strategy."""
        choices = [
            questionary.Choice(
                "保留原有 Hinting (推荐)",
                value="preserve"
            ),
            questionary.Choice(
                "移除 Hinting (高DPI屏幕)",
                value="strip"
            ),
        ]

        if self.hinting_processor.has_autohint_support():
            choices.insert(1, questionary.Choice(
                "使用 ttfautohint 重新生成",
                value="autohint"
            ))

        choices.append(questionary.Separator())
        choices.append(questionary.Choice("返回", value=None))

        return questionary.select(
            "选择 Hinting 策略:",
            choices=choices,
        ).ask()

    def generate_font(
        self,
        target: str,
        en_font: dict,
        cn_font: dict,
        weight_style: str,
        hinting_strategy: str,
        output_filename: Optional[str] = None
    ) -> Optional[str]:
        """
        Generate a replacement font.

        Returns:
            Path to generated font or None if failed
        """
        try:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                # Step 1: Handle variable fonts (instantiate to target weight)
                target_weight = weight_style_to_weight.get(weight_style, 400)

                en_font_path = en_font["path"]
                cn_font_path = cn_font["path"]

                # If source fonts are variable, instantiate them first
                if en_font.get("is_variable") and en_font.get("target_weight"):
                    progress.add_task("提取英文字体字重...", total=None)
                    handler = VariableFontHandler(en_font_path, en_font.get("index", 0) or 0)
                    temp_en = self.output_dir / f"_temp_en_{target_weight}.ttf"
                    handler.create_instance(en_font["target_weight"], str(temp_en))
                    en_font_path = str(temp_en)

                if cn_font.get("is_variable") and cn_font.get("target_weight"):
                    progress.add_task("提取中文字体字重...", total=None)
                    handler = VariableFontHandler(cn_font_path, cn_font.get("index", 0) or 0)
                    temp_cn = self.output_dir / f"_temp_cn_{target_weight}.ttf"
                    handler.create_instance(cn_font["target_weight"], str(temp_cn))
                    cn_font_path = str(temp_cn)

                # Step 2: Merge fonts
                task = progress.add_task("合并字体...", total=None)
                merged = merge_fonts(
                    en_font_path,
                    cn_font_path,
                    en_font_index=en_font.get("index", 0) or 0 if en_font_path == en_font["path"] else 0,
                    cn_font_index=cn_font.get("index", 0) or 0 if cn_font_path == cn_font["path"] else 0,
                )
                progress.update(task, completed=True)

                # Step 2: Apply metadata
                progress.add_task("应用元信息...", total=None)
                apply_target_metadata(
                    merged,
                    target,
                    weight_style,
                    str(self.config_dir / "font_targets.yaml")
                )

                # Step 3: Process hinting
                progress.add_task("处理 Hinting...", total=None)
                process_hinting(merged, hinting_strategy)

                # Step 4: Save output
                progress.add_task("保存字体...", total=None)

                # Use provided filename or generate one
                if output_filename:
                    output_name = output_filename
                else:
                    # Fallback to old logic
                    if target.startswith("microsoft_yahei"):
                        if weight_style == "Bold":
                            output_name = "msyhbd.ttf"
                        elif weight_style == "Light":
                            output_name = "msyhl.ttf"
                        else:
                            output_name = "msyh.ttf"
                    elif target == "segoe_ui_variable":
                        output_name = "SegUIVar.ttf"
                    else:
                        weight_suffix = {
                            "Regular": "",
                            "Bold": "b",
                            "Light": "l",
                            "Semibold": "sb",
                        }.get(weight_style, "")
                        output_name = f"segoeui{weight_suffix}.ttf"

                output_path = self.output_dir / output_name
                merged.save(str(output_path))

            return str(output_path)

        except Exception as e:
            import traceback
            console.print(f"[red]生成失败: {e}[/red]")
            console.print(f"[dim]{traceback.format_exc()}[/dim]")
            return None

    def show_fonts_list(self):
        """Display list of available fonts."""
        fonts = self.get_fonts()

        if not fonts:
            console.print("[yellow]未找到字体文件。请将字体放入 input/ 目录。[/yellow]")
            return

        # Group by script
        cjk_fonts = self.scanner.filter_by_script(fonts, "cjk")
        latin_fonts = self.scanner.filter_by_script(fonts, "latin")
        mixed_fonts = self.scanner.filter_by_script(fonts, "mixed")

        # Create table
        table = Table(title="可用字体", show_lines=True)
        table.add_column("字体名称", style="cyan")
        table.add_column("类型", style="green")
        table.add_column("字重", style="yellow")
        table.add_column("文件", style="dim")

        for font in fonts:
            script_label = {
                "cjk": "中日韩",
                "latin": "西文",
                "mixed": "混合",
                "unknown": "未知"
            }.get(font.get("primary_script", "unknown"), "未知")

            table.add_row(
                font["family"],
                script_label,
                str(font.get("weight_class", 400)),
                font["filename"]
            )

        console.print(table)
        console.print(f"\n共 {len(fonts)} 个字体")
        console.print(f"  中日韩: {len(cjk_fonts)}, 西文: {len(latin_fonts)}, 混合: {len(mixed_fonts)}")

    def workflow_generate(self, target: str):
        """Complete workflow for generating a replacement font."""
        fonts = self.get_fonts()

        if not fonts:
            console.print("[yellow]未找到字体文件。请将字体放入 input/ 目录。[/yellow]")
            return

        console.print(f"\n[cyan]生成目标: {TARGETS.get(target, target)}[/cyan]\n")

        # Get target weights for this font
        target_weights = TARGET_WEIGHTS.get(target, [("Regular", 400, "output.ttf")])

        console.print(f"[dim]需要生成 {len(target_weights)} 个字重: {', '.join(w[0] for w in target_weights)}[/dim]\n")

        # Step 1: Select English font family
        console.print("[bold]第 1 步:[/bold] 选择英文/数字字体家族")
        en_family_result = self.select_font_family(fonts, "选择英文字体家族:", script_filter="latin")
        if en_family_result is None:
            return
        en_family_name, en_family_info = en_family_result
        console.print(f"[green]已选择: {en_family_name}[/green]")

        # Step 2: Select Chinese font family
        console.print("\n[bold]第 2 步:[/bold] 选择中文字体家族")
        cn_family_result = self.select_font_family(fonts, "选择中文字体家族:", script_filter="cjk")
        if cn_family_result is None:
            return
        cn_family_name, cn_family_info = cn_family_result
        console.print(f"[green]已选择: {cn_family_name}[/green]")

        # Step 3: Select which weights to generate
        console.print("\n[bold]第 3 步:[/bold] 选择要生成的字重")

        # Build weight options with match status
        choices = []
        for style, weight, filename in target_weights:
            en_match = self.scanner.find_matching_weight(en_family_info, weight)
            cn_match = self.scanner.find_matching_weight(cn_family_info, weight)

            status = "✓" if en_match and cn_match else "⚠"
            en_status = f"EN: {en_match.get('weight_class', '?')}" if en_match else "EN: 无匹配"
            cn_status = f"CN: {cn_match.get('weight_class', '?')}" if cn_match else "CN: 无匹配"

            label = f"{status} {style} ({weight}) → {filename} [{en_status}, {cn_status}]"
            choices.append(questionary.Choice(label, value=(style, weight, filename)))

        choices.append(questionary.Separator())
        choices.append(questionary.Choice("全部字重", value="all"))
        choices.append(questionary.Choice("返回", value=None))

        weight_selection = questionary.select(
            "选择要生成的字重:",
            choices=choices,
            default="all",
        ).ask()

        if weight_selection is None:
            return
        elif weight_selection == "all":
            weight_selection = target_weights
        else:
            weight_selection = [weight_selection]

        # Step 4: Select hinting strategy
        console.print("\n[bold]第 4 步:[/bold] 选择 Hinting 策略")
        hinting = self.select_hinting_strategy()
        if hinting is None:
            return

        # Generate fonts
        console.print("\n[bold]生成中...[/bold]\n")

        generated = []
        for weight_style, target_weight, output_filename in weight_selection:
            # Find the best matching font for this weight
            en_font = self.scanner.find_matching_weight(en_family_info, target_weight)
            cn_font = self.scanner.find_matching_weight(cn_family_info, target_weight)

            if not en_font:
                console.print(f"[yellow]警告: {en_family_name} 没有匹配 {weight_style} 的字体，跳过[/yellow]")
                continue
            if not cn_font:
                console.print(f"[yellow]警告: {cn_family_name} 没有匹配 {weight_style} 的字体，跳过[/yellow]")
                continue

            # Make copies to avoid mutation
            en_font = en_font.copy()
            cn_font = cn_font.copy()

            # Set target weight for variable fonts
            if en_font.get("is_variable"):
                en_font["target_weight"] = target_weight
            if cn_font.get("is_variable"):
                cn_font["target_weight"] = target_weight

            console.print(f"[dim]生成 {weight_style}: EN={en_font.get('weight_class', 400)}, CN={cn_font.get('weight_class', 400)}[/dim]")

            output = self.generate_font(
                target,
                en_font,
                cn_font,
                weight_style,
                hinting,
                output_filename
            )
            if output:
                generated.append(output)

        if generated:
            console.print("\n[green]✓ 生成完成![/green]")
            console.print("\n生成的文件:")
            for path in generated:
                console.print(f"  • {path}")
            console.print("\n[dim]请手动通过 PE 环境替换系统字体文件[/dim]")

        # Pause before returning to menu
        console.print()
        questionary.press_any_key_to_continue("按任意键继续...").ask()

    def select_target_weights(
        self,
        target: str,
        en_font: dict,
        cn_font: dict
    ) -> Optional[List[tuple]]:
        """
        Select which weights to generate, with fallback for missing weights.

        Returns:
            List of (weight_style, weight_value, output_filename) tuples or None
        """
        target_weights = TARGET_WEIGHTS.get(target, [])
        if not target_weights:
            return [("Regular", 400, "output.ttf")]

        console.print(f"\n[cyan]{TARGETS[target]} 需要以下字重:[/cyan]")

        # Check if source fonts are variable (can provide any weight)
        en_is_variable = en_font.get("is_variable", False)
        cn_is_variable = cn_font.get("is_variable", False)

        choices = []
        for style, weight, filename in target_weights:
            label = f"{style} ({weight}) → {filename}"

            # If both fonts can provide this weight (variable or matching static)
            if en_is_variable and cn_is_variable:
                label = f"✓ {label}"
            elif en_is_variable or cn_is_variable:
                label = f"~ {label} [部分可变]"
            else:
                # Check if static fonts have matching weight
                en_weight = en_font.get("weight_class", 400)
                cn_weight = cn_font.get("weight_class", 400)
                if abs(en_weight - weight) <= 100 and abs(cn_weight - weight) <= 100:
                    label = f"✓ {label}"
                else:
                    label = f"⚠ {label} [需降级: EN={en_weight}, CN={cn_weight}]"

            choices.append(questionary.Choice(label, value=(style, weight, filename)))

        choices.append(questionary.Separator())
        choices.append(questionary.Choice("全部字重", value="all"))
        choices.append(questionary.Choice("返回", value=None))

        result = questionary.select(
            "选择要生成的字重:",
            choices=choices,
        ).ask()

        if result is None:
            return None
        elif result == "all":
            return target_weights
        else:
            return [result]

    def workflow_custom_font(self):
        """Workflow for creating a custom-named font."""
        fonts = self.get_fonts()

        if not fonts:
            console.print("[yellow]未找到字体文件。请将字体放入 input/ 目录。[/yellow]")
            return

        console.print("\n[cyan]创建自定义字体[/cyan]\n")

        # Get custom font name
        font_family = questionary.text(
            "输入字体家族名称:",
            default="My Custom Font"
        ).ask()
        if not font_family:
            return

        # Get output filename
        default_filename = font_family.replace(" ", "") + ".ttf"
        output_filename = questionary.text(
            "输出文件名:",
            default=default_filename
        ).ask()
        if not output_filename:
            return

        # Select English font family
        console.print("\n[bold]第 1 步:[/bold] 选择英文/数字字体家族")
        en_family_result = self.select_font_family(fonts, "选择英文字体家族:", script_filter="latin")
        if en_family_result is None:
            return
        en_family_name, en_family_info = en_family_result
        console.print(f"[green]已选择: {en_family_name}[/green]")

        # Select Chinese font family
        console.print("\n[bold]第 2 步:[/bold] 选择中文字体家族")
        cn_family_result = self.select_font_family(fonts, "选择中文字体家族:", script_filter="cjk")
        if cn_family_result is None:
            return
        cn_family_name, cn_family_info = cn_family_result
        console.print(f"[green]已选择: {cn_family_name}[/green]")

        # Select target weight
        console.print("\n[bold]第 3 步:[/bold] 选择目标字重")
        weight_choices = [
            questionary.Choice("全部字重 (Light/Regular/Medium/Semibold/Bold)", value="all"),
            questionary.Separator(),
            questionary.Choice("Light (300)", value=300),
            questionary.Choice("Regular (400)", value=400),
            questionary.Choice("Medium (500)", value=500),
            questionary.Choice("Semibold (600)", value=600),
            questionary.Choice("Bold (700)", value=700),
        ]
        target_weight = questionary.select(
            "选择目标字重:",
            choices=weight_choices,
            default="all",
        ).ask()
        if target_weight is None:
            return

        # Select hinting
        console.print("\n[bold]第 4 步:[/bold] 选择 Hinting 策略")
        hinting = self.select_hinting_strategy()
        if hinting is None:
            return

        # Determine weights to generate
        if target_weight == "all":
            weights_to_generate = [
                ("Light", 300),
                ("Regular", 400),
                ("Medium", 500),
                ("Semibold", 600),
                ("Bold", 700),
            ]
        else:
            # Single weight
            weight_name = {300: "Light", 400: "Regular", 500: "Medium", 600: "Semibold", 700: "Bold"}.get(target_weight, "Regular")
            weights_to_generate = [(weight_name, target_weight)]

        # Generate
        console.print("\n[bold]生成中...[/bold]\n")

        generated = []
        for weight_name, weight_value in weights_to_generate:
            # Find matching fonts for this weight
            en_font = self.scanner.find_matching_weight(en_family_info, weight_value)
            cn_font = self.scanner.find_matching_weight(cn_family_info, weight_value)

            if not en_font:
                console.print(f"[yellow]警告: {en_family_name} 没有匹配字重 {weight_value}，跳过[/yellow]")
                continue
            if not cn_font:
                console.print(f"[yellow]警告: {cn_family_name} 没有匹配字重 {weight_value}，跳过[/yellow]")
                continue

            # Make copies to avoid mutation
            en_font = en_font.copy()
            cn_font = cn_font.copy()

            # Set target weight for variable fonts
            if en_font.get("is_variable"):
                en_font["target_weight"] = weight_value
            if cn_font.get("is_variable"):
                cn_font["target_weight"] = weight_value

            # Generate output filename with weight suffix
            if len(weights_to_generate) > 1:
                # Multiple weights: FontName-Weight.ttf
                base_name = font_family.replace(" ", "")
                current_output = f"{base_name}-{weight_name}.ttf"
            else:
                current_output = output_filename

            console.print(f"[dim]生成 {weight_name} ({weight_value})...[/dim]")

            output = self.generate_custom_font(
                en_font,
                cn_font,
                font_family,
                current_output,
                hinting
            )

            if output:
                generated.append(output)

        if generated:
            console.print("\n[green]✓ 生成完成![/green]")
            console.print("\n生成的文件:")
            for path in generated:
                console.print(f"  • {path}")

        console.print()
        questionary.press_any_key_to_continue("按任意键继续...").ask()

    def generate_custom_font(
        self,
        en_font: dict,
        cn_font: dict,
        font_family: str,
        output_filename: str,
        hinting_strategy: str
    ) -> Optional[str]:
        """Generate a font with custom name."""
        try:
            from fontTools.ttLib import TTFont

            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                # Handle variable fonts
                en_font_path = en_font["path"]
                cn_font_path = cn_font["path"]

                if en_font.get("is_variable") and en_font.get("target_weight"):
                    progress.add_task("提取英文字体字重...", total=None)
                    handler = VariableFontHandler(en_font_path, en_font.get("index", 0) or 0)
                    temp_en = self.output_dir / "_temp_en_custom.ttf"
                    handler.create_instance(en_font["target_weight"], str(temp_en))
                    en_font_path = str(temp_en)

                if cn_font.get("is_variable") and cn_font.get("target_weight"):
                    progress.add_task("提取中文字体字重...", total=None)
                    handler = VariableFontHandler(cn_font_path, cn_font.get("index", 0) or 0)
                    temp_cn = self.output_dir / "_temp_cn_custom.ttf"
                    handler.create_instance(cn_font["target_weight"], str(temp_cn))
                    cn_font_path = str(temp_cn)

                # Merge fonts
                progress.add_task("合并字体...", total=None)
                merged = merge_fonts(
                    en_font_path,
                    cn_font_path,
                    en_font_index=en_font.get("index", 0) or 0 if en_font_path == en_font["path"] else 0,
                    cn_font_index=cn_font.get("index", 0) or 0 if cn_font_path == cn_font["path"] else 0,
                )

                # Apply custom metadata
                progress.add_task("应用自定义元信息...", total=None)
                self._apply_custom_metadata(merged, font_family)

                # Process hinting
                progress.add_task("处理 Hinting...", total=None)
                process_hinting(merged, hinting_strategy)

                # Save
                progress.add_task("保存字体...", total=None)
                output_path = self.output_dir / output_filename
                merged.save(str(output_path))

            return str(output_path)

        except Exception as e:
            console.print(f"[red]生成失败: {e}[/red]")
            return None

    def _apply_custom_metadata(self, font, font_family: str):
        """Apply custom font family name to font."""
        name_table = font["name"]
        postscript_name = font_family.replace(" ", "")

        # Name IDs to update
        name_entries = {
            1: font_family,           # Family
            2: "Regular",             # Subfamily
            3: f"1.0;{postscript_name}",  # Unique ID
            4: font_family,           # Full name
            5: "Version 1.0",         # Version
            6: postscript_name,       # PostScript name
            16: font_family,          # Typographic family
            17: "Regular",            # Typographic subfamily
        }

        # Apply to Windows platform
        for name_id, value in name_entries.items():
            name_table.setName(value, name_id, 3, 1, 0x409)

    def run(self):
        """Main application loop."""
        self.show_header()

        # Initial font scan
        fonts = self.get_fonts()
        if not fonts:
            console.print(
                "[yellow]提示: input/ 目录中未找到字体文件。\n"
                "请将要使用的字体文件放入 input/ 目录后重新运行。[/yellow]\n"
            )

        while True:
            choice = self.show_main_menu()

            if choice is None or choice == "exit":
                console.print("\n[dim]再见![/dim]\n")
                break

            elif choice == "refresh":
                self.get_fonts(refresh=True)
                console.print("[green]字体列表已刷新[/green]\n")

            elif choice == "list":
                self.show_fonts_list()
                questionary.press_any_key_to_continue("按任意键继续...").ask()

            elif choice == "yahei":
                self.workflow_generate("microsoft_yahei")

            elif choice == "segoe":
                self.workflow_generate("segoe_ui")

            elif choice == "segoe_var":
                self.workflow_generate("segoe_ui_variable")

            elif choice == "all":
                for target in ["microsoft_yahei", "segoe_ui"]:
                    self.workflow_generate(target)

            elif choice == "custom":
                self.workflow_custom_font()


def main():
    """Entry point."""
    try:
        app = CraftFontsApp()
        app.run()
    except KeyboardInterrupt:
        console.print("\n[dim]已取消[/dim]")
        sys.exit(0)
    except Exception as e:
        console.print(f"[red]错误: {e}[/red]")
        sys.exit(1)


if __name__ == "__main__":
    main()
