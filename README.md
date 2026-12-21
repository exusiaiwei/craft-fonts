# Craft-Fonts 🔤

**Windows 系统字体替换工具** - 合并中英文字体，生成可替换微软雅黑、Segoe UI 的自定义字体。

[![Python 3.10+](https://img.shields.io/badge/Python-3.10+-blue.svg)](https://www.python.org/)
[![License: MITNC-1.0](https://img.shields.io/badge/License-MITNC--1.0-red.svg)](LICENSE)

## ✨ 功能特性

- 🎨 **中英文字体自由组合** - 选择喜欢的英文字体和中文字体进行合并
- � **按字体家族选择** - 自动匹配多个字重，无需逐个选择字体文件
- 🔄 **可变字体支持** - 自动从可变字体中提取指定字重的静态实例
- 🔤 **多目标字体支持** - 微软雅黑 (3字重)、Segoe UI (6字重)、Segoe UI Variable
- ⚙️ **保留 Hinting** - 保持源字体的渲染指令以获得最佳显示效果
- 🎯 **自定义字体导出** - 创建自己命名的字体，支持批量生成多字重
- � **交互式 CLI** - 简单易用的命令行菜单界面

## 📷 预览

```
╭──────────────────────────╮
│ Craft-Fonts              │
│ Windows 系统字体替换工具 │
╰──────────────────────────╯

? 请选择操作:
  ❯ 生成 微软雅黑 替换字体 (3个字重)
    生成 Segoe UI 替换字体 (6个字重)
    创建自定义字体（自定义名称）
    查看可用字体列表
    退出
```

## 🚀 安装

### 使用 Pixi（推荐）

```bash
# 安装 pixi (如果还没有)
# Windows: winget install prefix-dev.pixi
# macOS/Linux: curl -fsSL https://pixi.sh/install.sh | bash

# 克隆项目
git clone https://github.com/yourusername/craft-fonts.git
cd craft-fonts

# 安装依赖
pixi install
```

### 使用 pip

```bash
pip install fonttools questionary rich pyyaml
```

## 📖 使用方法

### 运行程序

```bash
# 使用 pixi
pixi run run

# 或直接使用 python
python -m src.main
```

### 基本流程

1. 将源字体文件放入 `input/` 目录
2. 运行程序，选择操作：
   - **生成微软雅黑替换字体** - 生成 3 个字重 (Light/Regular/Bold)
   - **生成 Segoe UI 替换字体** - 生成 6 个字重
   - **创建自定义字体** - 自定义名称，支持全部字重
3. 选择英文字体家族和中文字体家族
4. 选择要生成的字重
5. 选择 Hinting 策略
6. 等待生成完成，输出文件在 `output/` 目录

### 替换系统字体

生成的字体需要在 **PE 环境** 或 **Linux Live USB** 下替换，因为 Windows 运行时系统字体被锁定。

替换路径：
- 微软雅黑: `C:\Windows\Fonts\msyh.ttc`, `msyhbd.ttc`, `msyhl.ttc`
- Segoe UI: `C:\Windows\Fonts\segoeui.ttf`, `segoeuib.ttf`, 等

## 📁 项目结构

```
craft-fonts/
├── input/              # 放置源字体文件
├── output/             # 生成的字体输出目录
├── config/
│   └── font_targets.yaml  # 目标字体元信息配置
├── src/
│   ├── main.py         # 主程序入口和 CLI
│   ├── font_merger.py  # 字体合并核心逻辑
│   ├── font_scanner.py # 字体扫描和分析
│   ├── metadata.py     # 元信息修改
│   ├── hinting.py      # Hinting 处理
│   ├── variable_font.py # 可变字体处理
│   └── ttc_builder.py  # TTC 构建
├── pixi.toml           # Pixi 包管理配置
└── README.md
```

## 🎨 支持的字体格式

- **输入**: TTF, OTF, TTC, OTC（包括可变字体）
- **输出**: TTF, TTC

## ⚙️ Hinting 策略

| 策略 | 说明 |
|------|------|
| 保留原有 (推荐) | 保持源字体的 Hinting 指令 |
| 使用 ttfautohint | 重新生成 Hinting（需安装 ttfautohint） |
| 移除 Hinting | 移除所有 Hinting 指令 |

## ⚠️ 注意事项

- 替换系统字体可能违反某些软件许可协议，请自行承担风险
- 建议在替换前 **备份原始字体文件**
- 某些应用可能对特定字体有依赖，替换后可能出现显示问题

## 📄 许可证

本项目的字体处理程序采用 [MITNC-1.0](LICENSE)。输入字体和合并后字体的使用、分发仍须遵守相应的字体许可。

## 🤝 贡献

欢迎提交 Issue 和 Pull Request！

---

Made with ❤️ for better Chinese font experience on Windows
