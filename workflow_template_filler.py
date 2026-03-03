#!/usr/bin/env python3
"""Template filling workflow for mixed files (text + optional OCR from images).

Usage examples:
  python workflow_template_filler.py init-config --output config.json
  python workflow_template_filler.py fill \
      --template template.txt \
      --materials ./materials \
      --output filled.txt \
      --config config.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

PLACEHOLDER_RE = re.compile(r"{{\s*([a-zA-Z0-9_\-\.]+)\s*}}")
TEXT_EXTENSIONS = {".txt", ".md", ".csv", ".json", ".yaml", ".yml", ".log"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".webp"}


@dataclass
class MaterialSnippet:
    source: str
    text: str


class MaterialReader:
    def __init__(self, materials_dir: Path):
        self.materials_dir = materials_dir

    def collect(self) -> List[MaterialSnippet]:
        snippets: List[MaterialSnippet] = []
        if not self.materials_dir.exists():
            raise FileNotFoundError(f"materials dir not found: {self.materials_dir}")

        for path in sorted(self.materials_dir.rglob("*")):
            if not path.is_file():
                continue
            suffix = path.suffix.lower()
            if suffix in TEXT_EXTENSIONS:
                text = self._read_text(path)
                if text.strip():
                    snippets.append(MaterialSnippet(source=str(path), text=text))
            elif suffix in IMAGE_EXTENSIONS:
                text = self._read_image_ocr(path)
                if text.strip():
                    snippets.append(MaterialSnippet(source=str(path), text=text))
        return snippets

    def _read_text(self, path: Path) -> str:
        for enc in ("utf-8", "gbk", "latin-1"):
            try:
                return path.read_text(encoding=enc)
            except UnicodeDecodeError:
                continue
        return path.read_text(errors="ignore")

    def _read_image_ocr(self, path: Path) -> str:
        try:
            import pytesseract
            from PIL import Image
        except Exception:
            return ""

        try:
            return pytesseract.image_to_string(Image.open(path), lang="chi_sim+eng")
        except Exception:
            return ""


class TemplateFiller:
    def __init__(self, template_path: Path):
        self.template_path = template_path
        self.template_text = template_path.read_text(encoding="utf-8")
        self.fields = sorted(set(PLACEHOLDER_RE.findall(self.template_text)))

    def fill(self, values: Dict[str, str]) -> str:
        def repl(match: re.Match[str]) -> str:
            key = match.group(1).strip()
            return values.get(key, match.group(0))

        return PLACEHOLDER_RE.sub(repl, self.template_text)


def load_config(config_path: Optional[Path]) -> Dict:
    if not config_path:
        return {}
    return json.loads(config_path.read_text(encoding="utf-8"))


def write_default_config(output: Path) -> None:
    default = {
        "field_hints": {
            "company_name": "公司名称",
            "project_name": "项目名",
            "amount": "金额",
        },
        "fixed_values": {
            "today": "2026-01-01"
        },
        "non_interactive": False,
    }
    output.write_text(json.dumps(default, ensure_ascii=False, indent=2), encoding="utf-8")


def suggest_value(field: str, hint: str, snippets: Iterable[MaterialSnippet]) -> List[Tuple[str, str]]:
    keywords = [field]
    if hint and hint not in keywords:
        keywords.append(hint)

    results: List[Tuple[str, str]] = []
    for snippet in snippets:
        lines = snippet.text.splitlines()
        for line in lines:
            normalized = line.strip()
            if not normalized:
                continue
            if any(k.lower() in normalized.lower() for k in keywords):
                results.append((snippet.source, normalized))
                if len(results) >= 5:
                    return results
    return results


def resolve_fields(
    fields: List[str],
    snippets: List[MaterialSnippet],
    field_hints: Dict[str, str],
    fixed_values: Dict[str, str],
    non_interactive: bool,
) -> Dict[str, str]:
    values: Dict[str, str] = {}

    for field in fields:
        if field in fixed_values:
            values[field] = str(fixed_values[field])
            continue

        hint = field_hints.get(field, "")
        candidates = suggest_value(field, hint, snippets)

        if non_interactive:
            values[field] = candidates[0][1] if candidates else ""
            continue

        print(f"\n字段: {field}")
        if hint:
            print(f"提示: {hint}")

        if candidates:
            print("候选内容:")
            for idx, (source, text) in enumerate(candidates, start=1):
                print(f"  [{idx}] {text}  ({source})")
        else:
            print("未找到候选内容，请手动输入。")

        user_input = input("请输入值（或输入候选编号）: ").strip()
        if user_input.isdigit() and 1 <= int(user_input) <= len(candidates):
            values[field] = candidates[int(user_input) - 1][1]
        else:
            values[field] = user_input

    return values


def cmd_fill(args: argparse.Namespace) -> int:
    template = TemplateFiller(Path(args.template))
    config = load_config(Path(args.config) if args.config else None)

    reader = MaterialReader(Path(args.materials))
    snippets = reader.collect()

    values = resolve_fields(
        template.fields,
        snippets,
        field_hints=config.get("field_hints", {}),
        fixed_values=config.get("fixed_values", {}),
        non_interactive=bool(args.non_interactive or config.get("non_interactive", False)),
    )

    filled = template.fill(values)
    out_path = Path(args.output)
    out_path.write_text(filled, encoding="utf-8")

    print(f"已输出: {out_path}")
    print("字段映射如下:")
    print(json.dumps(values, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="自动化读取材料并填充模板")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init-config", help="生成默认配置文件")
    p_init.add_argument("--output", required=True, help="配置文件输出路径")

    p_fill = sub.add_parser("fill", help="读取材料并填充模板")
    p_fill.add_argument("--template", required=True, help="模板文件路径")
    p_fill.add_argument("--materials", required=True, help="材料目录")
    p_fill.add_argument("--output", required=True, help="输出文件路径")
    p_fill.add_argument("--config", help="JSON配置文件")
    p_fill.add_argument("--non-interactive", action="store_true", help="非交互模式")

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "init-config":
        write_default_config(Path(args.output))
        print(f"默认配置已生成: {args.output}")
        return 0
    if args.command == "fill":
        return cmd_fill(args)

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
