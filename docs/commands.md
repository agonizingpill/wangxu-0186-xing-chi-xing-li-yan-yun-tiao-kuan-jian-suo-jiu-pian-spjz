# 行迟 · 行李延运条款检索纠偏接口字段

`POST /login` 接收 role 和 password，取返回的 token 写入 `Authorization: Bearer <token>`。默认会话一小时。`GET /catalog` 列出请求字段。输入不接受多余字段。`list` 是非空字符串的数组，可为空数组。`dict` 是 JSON 对象。时间值由上游提供，示例按同一业务时间基准重放。

`POST /actions/<命令>` 支持可选的 `Idempotency-Key` 与十进制版本头 `If-Match`。同一角色的请求号不可更换内容，重试返回首次提交的回执。读取最新值请查 `GET /records/<表名>?id=<主键>`。省略 id 返回分页结果，支持 limit、after 偏移和 URL 编码的 where 等值过滤 JSON。`GET /history/<表名>?id=<主键>&after=0` 返回版本序列。`GET /changes?after=0` 返回字段差异，后续传入 cursor。viewer 可查当前记录、历史和变更。

### 补偿条款

`POST /actions/issue`

请求字段为 clause (str)，scope (str)，after_hours (int)，until_hours (int)，tags (list)，wording (str)，current (bool)。首字段 `clause` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注原始字段。

常见拒绝代码包括 `unknown_scope`、`invalid_clause`、`scope_locked`、`no_topics`。

```json
{
  "clause": "A",
  "scope": "all",
  "after_hours": 4,
  "until_hours": 48,
  "tags": [
    "衣物",
    "延误"
  ],
  "wording": "定额补贴说明",
  "current": true
}
```

### 旅客问法归一

`POST /actions/ask`

请求字段为 question (str)，route (str)，hours (int)，terms (list)。首字段 `question` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注fingerprint。

常见拒绝代码包括 `case_frozen`、`bad_trip`、`no_query`。

```json
{
  "question": "q",
  "route": "domestic",
  "hours": 8,
  "terms": [
    "衣物",
    "延误"
  ]
}
```

### 同问法条款重排

`POST /actions/lookup`

请求字段为 answer (str)，question (str)。首字段 `answer` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注ranked、overlap、versions、applied。

常见拒绝代码包括 `unknown_or_used`。

```json
{
  "answer": "a",
  "question": "q"
}
```

### 坐席复核

`POST /actions/adjudicate`

请求字段为 verdict (str)，answer (str)，correct (str)，excluded (list)，reason (str)。首字段 `verdict` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注原始字段。

常见拒绝代码包括 `not_shown`、`review_exists`、`conflicting_feedback`、`outdated_clause`。

```json
{
  "verdict": "v",
  "answer": "a",
  "correct": "B",
  "excluded": [
    "A"
  ],
  "reason": "已核验垫付发票"
}
```

### 难负例采纳

`POST /actions/mine`

请求字段为 verdict (str)。首字段 `verdict` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注positive、negative、pos_rev、neg_rev、fingerprint。

常见拒绝代码包括 `unreviewed_or_used`、`easy_only`、`duplicate_pair`、`stale_pair`。

```json
{
  "verdict": "v"
}
```
