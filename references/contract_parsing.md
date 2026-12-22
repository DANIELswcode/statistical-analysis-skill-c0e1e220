# output_contract 解析、回填与核验（v3.0.0）

`scripts/contract_parse.py` 负责从输入中提取“结果必须有哪些字段”；`analyze.py::fill_contract`
负责把每个契约键映射成真实结果并放到 `result.json` 顶层。

## 1. 支持的契约形态（均不臆造字段名）

### 1.1 case.json 的 `output_contract`

```json
{
  "case_id": "case-01",
  "output_contract": {
    "cleaned_data": "清洗后的数据与质量报告",
    "descriptive_statistics": "描述统计",
    "p_value": "主检验 p 值",
    "effect_size": "与主检验匹配的效应量",
    "ci_lower": "效应量 95% CI 下限",
    "ci_upper": "效应量 95% CI 上限",
    "interpretation": "结果解释",
    "reproducibility": "代码、日志与复算证据"
  }
}
```

也支持：

- `list[str]`：`["cleaned_data", "p_value", ...]`
- `list[dict]`：`[{"key": "p_value", "description": "..."}, {"name": "effect_size"}, ...]`
- JSON Schema：
  ```json
  {"type": "object", "required": ["case_id", "p_value", "effect_size"],
   "properties": {"case_id": {"type": "string"}, "p_value": {"type": "number"},
                  "effect_size": {"type": "number"}, "optional_note": {"type": "string"}}}
  ```
  `required` 与 `properties` 都列入字段清单；`required` 缺失字段也会补入。
- `{"fields": [...]}`、`{"required": [...]}`、`{"output_contract": {...}}` 等包装。

### 1.2 task.md / 其它文档

`parse_contract_from_text` 会尝试：

- **JSON 代码块**（\`\`\`json）：解析对象；若是 JSON Schema / 含 output_contract 键，或代码块
  上文 600 字符内含 `output_contract/输出契约/result.json/required fields/必须字段` 等字样。
- **Markdown 字段表**（表头含 字段/field/key/name/参数 等；表头上方两行内必须是
  输出契约/输出字段/结果字段/必须字段/必填字段/required fields/output contract 等标题）。
  例：
  ```
  ## 输出契约
  | 字段 | 是否必填 | 说明 |
  |---|---|---|
  | `cleaned_data` | 是 | 清洗后的表 |
  | `effect_sizes` | 是 | 效应量 |
  ```
- **单行契约句**：同一行出现 `输出契约/输出字段/结果字段/必须字段/required fields/
  must include/必须包含/result.json` 等关键词时，取反引号标识符、snake_case 标识符、
  白名单运行时字段（case_id/status/sources/uncertainty/change_record/artifacts/...）。
- **YAML 列表**：`输出契约:` 标题下的 `- 字段名: 说明` 行。

提取是**保守**的：在真实 challenge task.md 上只会提取到
`artifacts, case_id, sources, uncertainty, change_record` 这类明确运行时字段，不会抓普通英文词。

### 1.3 独立契约文件

`discover` 会把非表格 `.json` 读入 `meta_docs`；文件名含 `contract/schema/required/契约/字段要求`
（如 `output_contract.json`、`result_schema.json`）时可直接是 schema 本身。`.md/.txt/.yaml/.yml`
文档也会被读入并参与解析。`task.md` 始终参与解析。

## 2. 规范化为扁平 `{字段: 说明}`

`normalize_contract(obj)`：

- JSON Schema `properties` + `required` → 字段名集合（每个描述取 description，required 标 "required"）；
- list-of-dict → 取 `key|name|field|id|output`；description 取 description/desc/requirement；
- plain dict → 跳过 `type/title/description/$schema/properties/required/...` 元键，其余键为字段；
- 递归解开 `output_contract`、`contract`、`fields` 等包装；
- 不把普通句子中的英文单词猜成字段。

## 3. 填写与映射顺序（`analyze.py::fill_contract`）

1. **精确同名**：`result` 顶层已有同名键（如 `p_value`, `effect_size`, `ci_lower`, `ci_upper`,
   `test`, `conclusion`, `n`, `mean`, `sd`, `median`, `cleaned_data` 等）→ 直接用其真实值；
2. **关键词**（`CONTRACT_RULES`，按具体到一般）：如 `confidence/置信/interval/区间`→`confidence_intervals`，
   `reproduc`→`reproducibility`，`clean/清洗/missing/缺失`→`cleaning`，`assum/正态/levene`→`assumptions`，
   `correl/相关`→`correlations`，`regress/回归/vif/bp`→`regression`，`effect/效应`→`effect_sizes`，
   `group_compare/组间/comparison`→`inference`，`p_value/pvalue/test_statistic`→`test_summary`；
   `ci` 仅作为**完整键名**或 `CI_KEYS` 的整键（ci/ci95/ci_95/95ci/...）匹配，不做子串；
3. **嵌套同名字段**：递归在 result 内找与契约键同名的字段（返回标量/列表）；
4. **通用块**：仍找不到时给 `{"available": true, "note": "...", "summary": ...,
   "analysis_plan": ..., "top_findings": [...], "artifacts": ...}`，并在 `contract.unmapped_fields`
   和 `output_contract_mapping[k].mapped_to="generic"` 标出，需人工补填真实值。

每个契约键同时放入 `output_contract_fields` 与 **result 顶层**（若顶层已有同名则不覆盖）。

## 4. 核验块

```json
"contract": {
  "status": "complete | partial | unknown",
  "source": ["case.json:output_contract", "task.md/task text"],
  "required_fields": ["..."],
  "present": ["..."],
  "missing": [],
  "unmapped_fields": [],
  "coverage": 1.0,
  "note": "..."
}
```

- `complete`：所有契约键在顶层有非 null 值且无 generic 兜底；
- `partial`：有缺失或有 `unmapped_fields`（需人工用真实结果补全，不得编造）；
- `unknown`：输入没有提供结构化 output_contract；仍按通用字段输出，不能伪称 complete。
- `contract_status` 是同一状态；`output_contract_mapping` 逐键记录 `mapped_to/rule/contract_desc`。

## 5. 自测覆盖

`eval/edge_tests.py`：
- 列表型契约（含 `p_value`, `sample_size`, `group_comparison`, `reproducibility`, `data_dictionary` 等）；
- task.md 中 JSON Schema 契约；
- 验证 `p_value/effect_size` 是标量、`ci_lower/ci_upper` 有值、`primary_result.kind` 正确、
  `contract.source` 含 task.md。

参考：`examples/example_case.json` 是最小输入示例（不是正式案例）；`examples/example_run.md`
展示一次实际调用。
