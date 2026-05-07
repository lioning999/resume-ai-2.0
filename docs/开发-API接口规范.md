# API接口规范 v1.1

## 🔌 规范定位

**API接口规范**是AI简历优化系统前后端交互的权威契约文档，定义了所有接口的路径、方法、参数、响应格式和错误码。本文档基于实际代码审查（2026-04-16）修正了原始文档的12处冲突，以本节为准。

> **权威性**：所有接口实现必须严格遵循本规范，前端调用也必须基于本规范。

---

## 🔧 前端 API 调用规范（强制）

**所有后端 API 调用必须集中在 `api.js`，其他 JS 文件禁止直接使用 `fetch()` 调用后端接口。**

### JS 加载模式

参照 `index.html` 的加载方式：

```html
<!-- index.html — 只加载一个入口模块 -->
<script type="module" src="/static/js/pages/ (split into index/diagnose/optimization/payment + shared.js)"></script>
```

- `static/js/pages/ (已拆分)`（入口模块）通过 `import` 导入 `api.js` 和 `components.js`
- `api.js` 封装所有后端 API 调用，每个接口一个导出函数，附带简短注释说明用途
- `components.js` 封装纯 UI 组件（弹窗、提示等），不涉及网络请求
- 页面级别的 JS（如 `interview-hub.js`）同样使用 `type="module"` 加载，通过 `import` 调用 `api.js`
- 如需在 HTML `onclick` 中使用模块内函数，在模块底部挂到 `window` 上（如 `window.openDetail = openDetail`）

### api.js 接口清单

| 函数 | 用途 |
|------|------|
| `callApi(endpoint, options)` | 统一 fetch 封装（自动加 token、baseUrl、错误处理） |
| `getToken()` | 从 sessionStorage 读取 JWT |
| `setToken(token)` | 写入 JWT 到 sessionStorage |
| `clearToken()` | 清除 JWT |
| `wechatLogin(code)` | POST /auth/wechat-login |
| `exchangeAuthCode(code)` | POST /auth/exchange |
| `getMemberInfo()` | GET /auth/info |
| `uploadResume(file)` | POST /resume/upload |
| `diagnoseResume(jobDesc, resumeText)` | POST /resume/diagnose |
| `optimizeResumeStream(resumeText, version, jobDesc, fixList, onData, onComplete, onError)` | POST /resume/optimize (SSE) |
| `createOrder(plan)` | POST /pay/create-order |
| `queryOrder(outTradeNo)` | GET /pay/order-status/{out_trade_no} |
| `fetchInterviewQuestionsStream(resumeText, jobDescription, onQuestion, onComplete, onError)` | POST /resume/interview-questions |

### 禁止事项

- ❌ 禁止在 `api.js` 以外的任何 JS 文件中直接调用 `fetch()` 访问后端
- ❌ 禁止在 HTML 中通过 `<script>` 标签加载 `api.js`（应通过 `import` 使用）
- ❌ 禁止在非模块脚本中硬编码 `baseUrl` 或 token 拼接

---

## 📋 接口总览

### 认证要求总览
| 接口 | 路径 | 是否需要JWT | 说明 |
|------|------|-------------|------|
| 微信登录 | POST /auth/wechat-login | ❌ 无需 | 微信OAuth2登录，返回JWT |
| 微信回调 | GET /auth/callback/wechat | ❌ 无需 | 微信服务器发起OAuth2回调 |
| Token交换 | POST /auth/exchange | ❌ 无需 | 用一次性code交换JWT |
| 获取会员信息 | GET /auth/info | ✅ Bearer Token | 获取用户剩余次数等信息 |
| 上传简历 | POST /resume/upload | ✅ Bearer Token | 上传PDF/DOCX文件 |
| 诊断简历 | POST /resume/diagnose | ✅ Bearer Token | AI诊断简历 |
| 优化简历 | POST /resume/optimize | ✅ Bearer Token | AI优化简历（支持SSE） |
| 生成面试题 | POST /resume/interview-questions | ✅ Bearer Token | AI流式(SSE)生成个性化面试题 |
| 创建订单 | POST /pay/create-order | ✅ Bearer Token | 创建微信支付订单 |
| 查询订单状态 | GET /pay/order-status/{out_trade_no} | ✅ Bearer Token | 查询订单支付状态 |
| 支付事件SSE | GET /pay/events/{out_trade_no} | ✅ Bearer Token | 支付结果SSE推送 |
| 支付回调 | POST /pay/notify | ❌ 无需 | 微信服务器支付回调 ⚠️待修复Bug |

### JWT请求头格式
```
Authorization: Bearer <access_token>
```

### 响应格式标准
**标准成功响应**：
```json
{
  "code": 200,
  "data": { "key": "value" },
  "message": "操作成功"
}
```

**标准错误响应**：
```json
{
  "code": 401,
  "data": null,
  "message": "认证失败：令牌验证失败"
}
```

**注意例外**（与标准不同，需特殊处理）：
- `/resume/upload`响应：`{"code": 0, "data": {"cleaned_text": "..."}}` — 无`message`字段，成功码为`0`
- `/auth/exchange`响应：`{"access_token": "...", "token_type": "bearer"}` — 无外层包装
- `/pay/create-order`响应：`{"qr_code_url": "...", "out_trade_no": "...", "amount": 999, "plan": 1}` — 无外层包装
- `/pay/notify`响应：`{"code": "SUCCESS", "message": "成功"}` — 微信格式

### 错误码体系
| HTTP状态码 | 异常类名 | 典型场景 |
|------------|---------|---------|
| 400 | ValidationError | 参数验证失败、文件格式错误、次数不足 |
| 401 | AuthenticationError | 未提供token、token无效或过期 |
| 403 | AuthorizationError / InsufficientQuotaError | 权限不足、次数不足 |
| 404 | ResourceNotFoundError | 会员不存在、订单不存在 |
| 500 | DatabaseError / AppError | 服务器内部错误 |
| 502 | ExternalServiceError | 微信API/AI服务调用失败 |
| 503 | ServiceUnavailableError | 系统服务不可用 |

**注意**：`code`字段值等于HTTP状态码本身（如`401`），**不是**自定义码（如`4001`）。

---

## 🔐 认证接口

### POST /auth/wechat-login — 微信登录

**描述**：使用微信OAuth2授权码登录，返回JWT令牌和用户信息。

**请求体**：
```json
{
  "code": "wx_code_from_wechat"
}
```

**成功响应（200）**：
```json
{
  "code": 200,
  "data": {
    "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
    "is_new_user": true,
    "diagnose_remain": 3,
    "optimize_remain": 0
  },
  "message": "登录成功"
}
```

**业务逻辑**：
1. 携带code请求微信API换取openid
2. `INSERT ... ON DUPLICATE KEY UPDATE`（防止重复赠送新用户次数）
3. 签发JWT（24h有效）
4. 返回token + 剩余次数（前端直接展示，无需再调`/auth/info`）

**错误响应**：
- 400：code格式无效
- 502：微信API调用失败

---

### GET /auth/callback/wechat — 微信登录回调（OAuth2网页授权）

**描述**：微信OAuth2网页授权回调接口，由微信服务器调用。

**查询参数**：
- `code`（必填）：微信授权码
- `state`（必填）：防CSRF状态参数

**响应**：
- 成功：302重定向 → `https://{DOMAIN}{FRONTEND_INDEX_PATH}?auth_code={URL编码的一次性code}`
- 失败：302重定向 → `https://{DOMAIN}{FRONTEND_INDEX_PATH}?error=wechat_login_failed`

**安全设计**：不在URL中暴露JWT，改用一次性`auth_code`（5分钟有效，单次使用）。

---

### POST /auth/exchange — Token交换

**描述**：用一次性auth_code交换正式的JWT令牌。

**请求体**：
```json
{
  "code": "URL编码后的auth_code"
}
```

**成功响应（200）**：⚠️ 此接口无外层包装，直接返回
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer"
}
```

**错误码**（注意：code字段值为HTTP状态码本身，非自定义码）：
- 400：code格式无效（长度不足10位）
- 401：auth_code无效或已过期

---

### GET /auth/info — 获取会员信息

**描述**：获取当前登录用户的会员信息，包括剩余次数等。

**成功响应（200）**：
```json
{
  "code": 200,
  "data": {
    "openid": "oABCD1***",
    "member_type": "free",
    "diagnose_remain": 2,
    "optimize_remain": 0,
    "version": 1,
    "created_at": "2026-04-01T10:00:00",
    "updated_at": "2026-04-16T08:30:00"
  },
  "message": "获取成功"
}
```

**注意**：
- 没有`is_member`字段（原文档错误），使用`member_type !== "free"`判断付费状态
- `version`是整数，不是字符串
- openid已脱敏显示（前6位+`***`）

---

## 📄 简历接口

### POST /resume/upload — 上传简历

**描述**：上传PDF或DOCX格式的简历文件，返回清洗后的文本。

**请求**：`multipart/form-data`
- 字段名：`file`
- 内容类型：文件二进制数据

**支持格式**：
- PDF（.pdf）
- Word 2007+（.docx）
- **不支持**：.doc格式

**限制**：
- 文件大小：最大5MB（5242880字节）
- 文件名：不能为空

**成功响应（200）**：⚠️ code为0，无message字段
```json
{
  "code": 0,
  "data": {
    "cleaned_text": "张三 | 手机: 138xxxx8888...\n工作经历\n..."
  }
}
```

**判断成功**：HTTP状态码200且`code === 0`

**错误响应**：
- 400：文件格式不支持、文件过大、文件名为空
- 401：未提供有效token
- 500：文件解析失败

---

### POST /resume/diagnose — 诊断简历

**描述**：使用AI对简历进行诊断，返回诊断报告并扣减1次诊断次数。

**请求体**：
```json
{
  "job_description": "Java开发工程师，3年经验，最大1000字符",
  "resume_text": "简历文本内容，最大10000字符"
}
```

**成功响应（200）**：
```json
{
  "code": 200,
  "message": "诊断成功",
  "data": {
    "diagnose_result": {
      "matching_keywords": ["Python", "MySQL", "Flask"],
      "missing_keywords": ["Docker", "FastAPI", "Redis"],
      "dimensions": [
        {
          "name": "技能匹配度",
          "level": "待提升",
          "priority": "P0",
          "issue_quote": "简历中未找到Docker相关经验",
          "suggestion": "JD明确要求Docker，这是硬性条件..."
        }
      ],
      "overall": "待优化简历",
      "summary": "核心问题是缺少JD要求的Docker和K8s关键词..."
    },
    "diagnose_remain": 2
  }
}
```

**注意**：AI返回字段为`matching_keywords`、`missing_keywords`、`dimensions`（含`name/level/priority/issue_quote/suggestion`）、`overall`（字符串）、`summary`。

**业务流程**：
1. 预检查`diagnose_remain > 0`（不足返回400）
2. **释放数据库连接**（宪法要求）
3. 调用 AI（非流式，`stream=False`, `enable_thinking=True`）
4. AI成功后重新获取连接，乐观锁扣减`diagnose_remain - 1`（`version`字段防并发）
5. 返回结果

**错误响应**：
- 400：参数非法
- 403：次数不足
- 401：未提供有效token
- 404：会员不存在
- 502：AI服务调用失败

---

### POST /resume/interview-questions — 生成面试题

**描述**：AI根据简历内容和目标岗位，流式生成6道个性化面试题。使用SSE（Server-Sent Events）逐题推送，第一题约8秒到达，全部生成约30-60秒。不扣减次数，仅需JWT鉴权。

**请求体**：
```json
{
  "resume_text": "简历全文（≥100字）",
  "job_description": "岗位描述（≥20字）"
}
```

**响应格式**：`Content-Type: text/event-stream`

| SSE事件 | 格式 | 说明 |
|---------|------|------|
| `question` | `event: question\ndata: {"q":"...","intent":"...","difficulty":"必问","difficultyClass":"must","hint":"...","reference":"..."}\n\n` | 每完成一道题立即推送，共6次 |
| `heartbeat` | `event: heartbeat\ndata: {}\n\n` | 每30秒心跳保持连接 |
| `complete` | `event: complete\ndata: {"total":6}\n\n` | 全部生成完成 |

**前端消费方式**（非 EventSource，使用 fetch + ReadableStream）：
```javascript
const response = await fetch('/resume/interview-questions', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    'Authorization': `Bearer ${token}`
  },
  body: JSON.stringify({ resume_text, job_description })
});
// 通过 reader.read() 循环解析 SSE 行协议
// question 事件 → 逐题渲染到页面
// complete 事件 → 清理加载态、写入 sessionStorage
```

**错误响应**：
- 400：参数非法或长度不足
- 401：未提供有效token
- 502：AI服务调用失败

---

### POST /resume/optimize — 优化简历（支持SSE）

**描述**：使用AI对简历进行优化，支持流式（SSE）和非流式两种模式。

**请求体**：
```json
{
  "resume_text": "简历文本，最大10000字符",
  "version": "A",
  "stream": true,
  "job_description": "Java开发工程师，3年经验...（可选）",
  "fix_list": [{"dimension": "经验说服力", "priority": "P0", "issue": "...", "direction": "..."}]
}
```

**参数说明**：
- `version`：优化版本，只接受`A`、`B`、`C`（大小写均可）。传入其他值（如`"1"`）返回400。
- `stream`：是否使用流式输出，`true`为SSE流式，`false`为普通JSON响应
- `job_description`：（可选）目标岗位描述，供AI优化时参考方向
- `fix_list`：（可选）诊断修复清单，从诊断结果提取的P0/P1项

#### 非流式响应（`stream=false`）

**成功响应（200）**：
```json
{
  "code": 200,
  "message": "优化成功",
  "data": {
    "optimized_text": "优化后的完整简历内容...",
    "optimize_remain": 3
  }
}
```

#### 流式响应（`stream=true`，SSE）

**响应头**：
```
Content-Type: text/event-stream
Cache-Control: no-cache
Connection: keep-alive
```

**事件格式**：
```
data: {"event": "chunk", "optimized_text": "优化内容片段1"}

data: {"event": "chunk", "optimized_text": "优化内容片段2"}

event: heartbeat
data: {}

data: {"event": "done", "optimize_remain": 3}
```

**流式错误事件**：
```
data: {"event": "error", "message": "AI优化服务返回空内容", "code": "SERVICE_UNAVAILABLE"}
```

**业务流程（流式）**：
1. 预检查`optimize_remain > 0`（不足返回400；10分钟内有pending订单返回"支付处理中"）
2. 建立SSE连接
3. 收到AI**第一个数据块**时，简单扣减`optimize_remain - 1`（轻量级MVP无乐观锁）
4. 推送完成 → 发送`done`事件（携带剩余次数）→ 删除内存缓存
5. 超时：10分钟；心跳：30秒

**错误响应**：
- 400：参数非法、version值非法
- 403：次数不足
- 401：未提供有效token
- 404：会员不存在
- 502：AI服务调用失败

---

## 💰 支付接口

### POST /pay/create-order — 创建订单

**描述**：创建微信支付订单，返回支付二维码等信息。

**请求体**：
```json
{
  "plan": 1
}
```

**参数说明**：
- `plan`：套餐ID，有效值：`1`（基础套餐）、`2`（高级套餐）

**成功响应（200）**：⚠️ 无外层包装，直接返回对象
```json
{
  "qr_code_url": "weixin://wxpay/bizpayurl?pr=xxx",
  "out_trade_no": "ORDER1a2b3c4d17139876541f2e3d",
  "amount": 1000,
  "plan": 1
}
```

**注意**：字段名为`qr_code_url`（不是`qr_code`）

**错误响应**：
- 400：plan参数非法
- 401：未提供有效token
- 404：套餐不存在

---

### GET /pay/order-status/{out_trade_no} — 查询订单状态

**描述**：查询指定订单的支付状态。

**路径参数**：
- `out_trade_no`：商户订单号

**成功响应（200）**：
```json
{
  "out_trade_no": "ORDER...",
  "status": "pending",
  "amount": 1000,
  "times": 1,
  "created_at": "2026-04-16T10:00:00",
  "paid_at": null
}
```

**状态说明**：
- `"pending"`：未支付
- `"paid"`：已支付

**注意**：没有`"FAILED"`、`"SUCCESS"`等大写状态。

**错误响应**：
- 401：未提供有效token
- 404：订单不存在

---

### GET /pay/events/{out_trade_no} — 支付事件SSE

**描述**：通过SSE推送支付结果事件。

**路径参数**：
- `out_trade_no`：商户订单号

**响应头**：
```
Content-Type: text/event-stream
Cache-Control: no-cache
Connection: keep-alive
```

**事件格式**：
```
data: {"heartbeat": true}

data: {"event": "paid", "out_trade_no": "ORDER..."}
```

**前端处理**：
收到`paid`事件 → 前端关闭SSE连接 → 调用`GET /auth/info`刷新剩余次数

**超时设置**：连接保持10分钟（600秒），心跳间隔30秒

---

### POST /pay/notify — 微信支付回调（微信服务器发起）

**描述**：微信支付结果回调接口，由微信服务器调用。

**请求头**（由微信设置）：
- `Wechatpay-Signature`：签名
- `Wechatpay-Timestamp`：时间戳
- `Wechatpay-Nonce`：随机数
- `Wechatpay-Serial`：序列号

**成功响应**：
```json
{ "code": "SUCCESS", "message": "成功" }
```

**失败响应（400）**：
```json
{ "code": "FAIL", "message": "签名验证失败" }
```

**业务逻辑**：
1. 用`wechatpayv3` SDK验签 + AES-GCM解密
2. 幂等检查（已`paid`且`transaction_id`相同 → 直接返回成功）
3. 事务内`SELECT FOR UPDATE`行锁更新订单状态为`paid`
4. 增加`optimize_remain`和`diagnose_remain`
5. 推送SSE事件通知前端

**注意**：此接口**必须**加入JWT中间件的`EXCLUDE_PATHS`（当前有Bug #2）。

---

## 📝 Pydantic模型定义

### 认证相关模型
```python
class WechatLoginRequest(BaseModel):
    code: str = Field(..., min_length=1, description="微信授权码")

class TokenExchangeRequest(BaseModel):
    code: str = Field(..., min_length=10, description="一次性auth_code")
```

### 简历相关模型
```python
class DiagnoseRequest(BaseModel):
    resume_text: str = Field(..., description="简历文本")
    job_description: str = Field(..., description="职位描述")

class InterviewRequest(BaseModel):
    resume_text: str = Field(..., min_length=100, description="简历文本")
    job_description: str = Field(..., min_length=20, description="职位描述")

class OptimizeRequest(BaseModel):
    resume_text: str = Field(..., max_length=10000, description="简历文本")
    version: str = Field(..., description="优化版本，只接受A/B/C（大小写均可）")
    stream: bool = Field(default=False, description="是否流式输出")
    job_description: Optional[str] = Field(default=None, max_length=1000, description="岗位描述")
    fix_list: Optional[list] = Field(default=None, description="诊断修复清单 [{dimension,priority,issue,direction}]")
```

### 支付相关模型
```python
class CreateOrderRequest(BaseModel):
    plan: int = Field(..., ge=1, le=2, description="套餐ID：1=基础套餐，2=高级套餐")
```

### 响应模型
```python
class StandardResponse(BaseModel):
    code: int
    data: Optional[Any] = None
    message: str

class DiagnoseResponse(BaseModel):
    diagnose_result: Dict[str, Any]
    diagnose_remain: int

class OptimizeResponse(BaseModel):
    optimized_text: str
    optimize_remain: int
```

---

## 🔧 接口调用示例

### cURL示例

**微信登录**：
```bash
curl -X POST "https://ai.zgnongda.cn/auth/wechat-login" \
  -H "Content-Type: application/json" \
  -d '{"code": "wx_code"}'
```

**上传简历**：
```bash
curl -X POST "https://ai.zgnongda.cn/resume/upload" \
  -H "Authorization: Bearer your_jwt_token" \
  -F "file=@resume.pdf"
```

**诊断简历**：
```bash
curl -X POST "https://ai.zgnongda.cn/resume/diagnose" \
  -H "Authorization: Bearer your_jwt_token" \
  -H "Content-Type: application/json" \
  -d '{"job_description": "Java开发", "resume_text": "简历内容..."}'
```

**流式优化**：
```bash
curl -X POST "https://ai.zgnongda.cn/resume/optimize" \
  -H "Authorization: Bearer your_jwt_token" \
  -H "Content-Type: application/json" \
  -d '{"resume_text": "简历内容...", "version": "A", "stream": true}'
```

### JavaScript示例

**统一API封装**：
```javascript
const api = {
  async request(method, url, data = null) {
    const token = sessionStorage.getItem('access_token');
    const headers = { 'Content-Type': 'application/json' };
    if (token) headers['Authorization'] = `Bearer ${token}`;

    const config = { method, headers };
    if (data) config.body = JSON.stringify(data);

    const response = await fetch(url, config);
    const result = await response.json();

    if (response.status === 401) {
      sessionStorage.removeItem('access_token');
      window.location.href = 'index.html';
      return;
    }
    return result;
  },
  post: (url, data) => api.request('POST', url, data),
  get: (url) => api.request('GET', url)
};
```

**流式优化处理**：
```javascript
async function startSSE(url, payload, { onChunk, onDone, onError }) {
  const token = sessionStorage.getItem('access_token');
  try {
    const response = await fetch(url, {
      method: 'POST',
      headers: {
        'Authorization': `Bearer ${token}`,
        'Content-Type': 'application/json'
      },
      body: JSON.stringify(payload)
    });

    if (!response.ok) {
      const err = await response.json();
      onError(err);
      return;
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop();

      for (const line of lines) {
        if (!line.startsWith('data:')) continue;
        const jsonStr = line.slice(5).trim();
        if (!jsonStr) continue;
        try {
          const data = JSON.parse(jsonStr);
          if (data.event === 'chunk') onChunk(data.optimized_text);
          else if (data.event === 'done') onDone(data);
          else if (data.event === 'error') onError(data);
        } catch (e) {
          console.error('SSE parse error:', e);
        }
      }
    }
  } catch (err) {
    onError({ message: '网络连接中断，请重试' });
  }
}
```

---

## ⚠️ 已知接口问题

### Bug #3 — /resume/upload响应格式不统一
**问题**：成功码为`0`（非200），且无`message`字段，与系统其他接口不一致。
**影响**：前端需特殊处理，判断逻辑为`HTTP 200 + code === 0`（而非`code === 200`）。
**建议修复**：统一改为`code: 200`，添加`message`字段。

### Bug #4 — /pay/create-order响应无外层包装
**问题**：响应直接返回`{qr_code_url, out_trade_no, amount, plan}`，无`code/data/message`包装。
**影响**：前端需对此接口做特殊处理，不能用通用解析函数。

### ✅ 已修复 — /pay/notify已加入中间件排除列表
**原 Bug #2**：`EXCLUDE_PATHS`未包含`/pay/notify`，导致微信支付回调被JWT中间件拦截。
**修复状态**：已在 [middleware.py](../resume-ai/resume_api/middleware.py) 的 `EXCLUDE_PATHS` 中添加 `"/pay/notify"`。

---

## 📊 接口测试清单

### 认证模块测试
- [ ] POST /auth/wechat-login：新用户登录 → 返回token + 剩余次数
- [ ] POST /auth/wechat-login：老用户登录 → 次数不重复赠送
- [ ] POST /auth/exchange：有效auth_code → 返回JWT
- [ ] POST /auth/exchange：无效auth_code → 返回401
- [ ] GET /auth/info：有效token → 返回用户信息
- [ ] GET /auth/info：无效token → 返回401

### 简历模块测试
- [ ] POST /resume/upload：PDF文件 → 返回cleaned_text（code=0）
- [ ] POST /resume/upload：DOCX文件 → 返回cleaned_text
- [ ] POST /resume/upload：.doc文件 → 返回400
- [ ] POST /resume/upload：>5MB文件 → 返回400
- [ ] POST /resume/diagnose：有次数 → 返回诊断报告，扣减1次
- [ ] POST /resume/diagnose：无次数 → 返回403
- [ ] POST /resume/optimize（stream=false）：返回完整优化文本
- [ ] POST /resume/optimize（stream=true）：SSE流式输出

### 支付模块测试
- [ ] POST /pay/create-order：plan=1 → 返回qr_code_url
- [ ] POST /pay/create-order：plan=3 → 返回400
- [ ] GET /pay/order-status：pending订单 → 返回状态
- [ ] GET /pay/events：建立SSE连接 → 收到心跳
- [ ] POST /pay/notify：模拟微信回调 → 返回SUCCESS

### 错误处理测试
- [ ] 所有接口无token → 返回401（排除接口除外）
- [ ] 所有接口无效token → 返回401
- [ ] 参数缺失 → 返回400
- [ ] 参数格式错误 → 返回400
- [ ] AI服务不可用 → 返回502

---

> **规范提醒**：所有接口实现必须严格遵循本规范，确保前后端交互一致性。如有变更需求，必须先更新本文档，再修改代码。

**规范版本**：v1.1  
**最后更新**：2026-05-03  
**维护团队**：开发团队  
**下次审查**：接口变更时  
**关联文档**：[开发-架构宪法.md](开发-架构宪法.md)、[配置-数据库设计规范.md](配置-数据库设计规范.md)

> **联动更新**：本文档任一模块（认证/简历/支付）新增或修改 API 时，必须同步检查：
> - [开发-异常处理与错误码规范文档.md](开发-异常处理与错误码规范文档.md) — 对应模块的错误场景表
> - [开发-架构宪法.md](开发-架构宪法.md) — 目录结构/技术栈/ADR
> - [开发-前端页面流程与状态管理文档.md](开发-前端页面流程与状态管理文档.md) — 页面/JS模块/sessionStorage keys 清单