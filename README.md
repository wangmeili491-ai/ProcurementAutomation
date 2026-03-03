# Procurement Automation - 模板填充工作流

这个仓库现在包含一个可复用的工作流脚本：`workflow_template_filler.py`。

它可以：
1. 读取模板中的占位符（形如 `{{field_name}}`）。
2. 扫描你提供的材料目录（文本文件 + 可选 OCR 图片识别）。
3. 按字段给出候选内容，并支持你逐项确认（交互模式）。
4. 输出填充后的最终文件，便于复用。

## 快速开始

```bash
python workflow_template_filler.py init-config --output config.json
```

编辑 `config.json`：
- `field_hints`: 每个字段的提示词（帮助匹配候选内容）
- `fixed_values`: 固定值字段（每次自动填）
- `non_interactive`: 是否非交互

执行填充：

```bash
python workflow_template_filler.py fill \
  --template examples/template.txt \
  --materials examples/materials \
  --output examples/output.txt \
  --config config.json
```

## 模板格式

示例：

```text
项目名称：{{project_name}}
采购方：{{company_name}}
预算金额：{{amount}}
日期：{{today}}
```

## 材料支持

- 文本：`.txt .md .csv .json .yaml .yml .log`
- 图片：`.png .jpg .jpeg .bmp .tiff .webp`（需要安装 `pytesseract` + `Pillow`）

如果未安装 OCR 依赖，脚本会自动跳过图片识别，不影响文本材料流程。

## 你下一步怎么给我样例

你可以给我：
1. 一份真实模板（或脱敏模板）
2. 2~3 份样例材料（文本或图片）
3. 字段到业务含义的对应关系（例如 `amount` = "含税总价"）

我可以再帮你把 `config.json` 和字段抽取策略调到更贴近你场景。
