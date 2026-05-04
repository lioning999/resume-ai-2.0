# 需求-JWT验证与页面权限 v1.1

> **文档定位**：定义 JWT 认证中间件的行为规范，明确哪些页面/接口需要认证、哪些公开访问，以及 CORS 跨域策略。作为后端中间件和前端权限控制的唯一需求基准。
>
> **最后更新**：2026-05-03

---

## 目录

1. [功能概述](#1-功能概述)
2. [JWT 令牌规范](#2-jwt-令牌规范)
3. [中间件认证流程](#3-中间件认证流程)
4. [路径权限矩阵](#4-路径权限矩阵)
5. [CORS 跨域策略](#5-cors-跨域策略)
6. [前端 Token 管理](#6-前端-token-管理)
7. [异常响应规范](#7-异常响应规范)
8. [中间件配置与顺序](#8-中间件配置与顺序)
9. [验收清单](#9-验收清单)

---

## 1. 功能概述

### 1.1 一句话定位

JWT 认证中间件拦截所有 HTTP 请求，对需要保护的路径强制验证 JWT 令牌，确保未登录用户无法访问受保护页面和接口。

### 1.2 架构位置

```
请求 → CORS 中间件（最外层）→ JWT 认证中间件（内层）→ 路由处理器
         ↑                            ↑
    处理 OPTIONS 预检             验证 Bearer token
    添加 CORS 响应头              注入 request.state.openid
```

### 1.3 涉及文件

| 层级 | 文件 | 职责 |
|------|------|------|
| 应用入口 | [main.py](../resume-ai/resume_api/main.py) | 注册中间件、配置中间件顺序 |
| 中间件层 | [middleware.py](../resume-ai/resume_api/middleware.py) | JWT 验证逻辑、路径排除 |
| 工具层 | [utils/jwt.py](../resume-ai/resume_api/utils/jwt.py) | JWT 签发/验证 |
| 工具层 | [utils/exceptions.py](../resume-ai/resume_api/utils/exceptions.py) | 异常定义 |
| 路由层 | [routes/auth.py](../resume-ai/resume_api/routes/auth.py) | `/auth/info` 会员信息接口 |
| 前端 | [resume_web/static/js/api.js](../resume-ai/resume_web/static/js/api.js) | Token 注入请求头 |
| 前端 | [resume_web/static/js/main.js](../resume-ai/resume_web/static/js/main.js) | 页面权限检查 |

---

## 2. JWT 令牌规范

### 2.1 令牌结构

```
Header:  {"alg": "HS256", "typ": "JWT"}
Payload: {"sub": "{openid}", "exp": 1234567890}
Signature: HMAC-SHA256(header.payload, SECRET_KEY)
```

### 2.2 配置项

| 配置项 | 来源 | 默认值 | 说明 |
|--------|------|--------|------|
| `JWT_SECRET_KEY` | `.env` | 必填 | 签名密钥，至少 64 位随机字符串 |
| `JWT_ALGORITHM` | `.env` | `HS256` | 签名算法 |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | `.env` | `1440`（24小时） | 令牌有效期 |

### 2.3 令牌生命周期

```
生成: POST /auth/wechat-login 成功 → create_jwt(openid)
   ↓
存储: 前端 sessionStorage.setItem("access_token", token)
   ↓
使用: 每次 API 请求 → Authorization: Bearer {token}
   ↓
验证: jwt_auth_middleware → verify_jwt(token) → 提取 openid
   ↓
过期: 24h 后 JWT 自动失效 → verify_jwt 抛 JWTError → 返回 401
   ↓
续期: 不支持自动续期，过期后需重新登录
```

---

## 3. 中间件认证流程

### 3.1 请求处理流程

```
1. 请求到达
     ↓
2. request.method == "OPTIONS" ?
   ├─ 是 → 直接放行（CORS 预检不含 Authorization 头）
   └─ 否 → 继续
     ↓
3. 路径在 EXCLUDE_PATHS 中？
   ├─ 是 → 放行，不验证 token
   └─ 否 → 继续
     ↓
4. 提取 Authorization 头
   ├─ 不存在 → 返回 401
   └─ 存在 → 继续
     ↓
5. 解析 Bearer token
   ├─ 格式错误 → 返回 401
   └─ 正确 → 继续
     ↓
6. 调用 verify_jwt(token)
   ├─ 验证失败 → 返回 401
   └─ 验证成功 → 获取 openid
     ↓
7. request.state.openid = openid
     ↓
8. call_next(request) → 路由处理
```

### 3.2 关键代码位置

| 处理步骤 | 文件:行号 |
|----------|-----------|
| OPTIONS 豁免 | [middleware.py:24-25](../resume-ai/resume_api/middleware.py#L24-L25) |
| 路径排除检查 | [middleware.py:27-30](../resume-ai/resume_api/middleware.py#L27-L30) |
| Token 缺失 → 401 | [middleware.py:36-41](../resume-ai/resume_api/middleware.py#L36-L41) |
| Token 格式错误 → 401 | [middleware.py:43-52](../resume-ai/resume_api/middleware.py#L43-L52) |
| JWT 验证失败 → 401 | [middleware.py:63-72](../resume-ai/resume_api/middleware.py#L63-L72) |
| 验证成功注入 openid | [middleware.py:58-62](../resume-ai/resume_api/middleware.py#L58-L62) |

---

## 4. 路径权限矩阵

### 4.1 公开路径（无需认证）

| 路径 | HTTP 方法 | 说明 |
|------|-----------|------|
| `/` | GET | 根路径，服务状态 |
| `/health` | GET | 健康检查 |
| `/docs` | GET | Swagger 文档 |
| `/redoc` | GET | ReDoc 文档 |
| `/openapi.json` | GET | OpenAPI Schema |
| `/auth/wechat-login` | POST | 微信登录 |
| `/auth/callback/wechat` | GET | 微信 OAuth2 回调 |
| `/auth/exchange` | POST | auth_code 交换 token |
| `/pay/notify` | POST | 微信支付回调 |
| `/static` | GET | 静态资源 |

### 4.2 受保护路径（需要有效 JWT）

除上述公开路径之外的所有路径都需要认证，包括但不限于：

| 路径 | HTTP 方法 | 说明 |
|------|-----------|------|
| `/auth/info` | GET | 获取会员信息 |
| `/resume/upload` | POST | 上传简历 |
| `/resume/diagnose` | POST | 简历诊断 |
| `/resume/optimize` | POST | 流式简历优化 |
| `/pay/create-order` | POST | 创建支付订单 |
| `/pay/order-status/{out_trade_no}` | GET | 查询订单状态 |

### 4.3 排除路径维护规则

- 新增公开接口时，必须同步更新 `EXCLUDE_PATHS` 列表
- 使用 `startswith` 前缀匹配，注意避免过度匹配（如 `/auth` 会匹配所有 `/auth*` 路径）
- 支付回调 `/pay/notify` 不应被移除【宪法级约束】

### 4.4 前端页面权限

所有功能页面（index、diagnose、optimization、payment）在加载时通过 `checkLogin()` 检查登录状态：

```javascript
async function checkLogin() {
    const token = getToken();
    if (token) {
        // 有 token → 验证有效性
        const info = await getMemberInfo();
        // 成功 → 显示主功能页面
        // 失败（401）→ 清除 token，显示登录页
    } else {
        // 无 token → 显示登录页
    }
}
```

---

## 5. CORS 跨域策略

### 5.1 配置

```python
# main.py
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,   # 默认 ["*"]
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
    allow_headers=["*"],
    expose_headers=["*"],
    max_age=600,                         # 预检缓存 10 分钟
)
```

### 5.2 中间件顺序约束（关键）

```
CORSMiddleware 必须是执行链的最外层

正确顺序:
  1. 先注册 JWT 中间件（内层）
  2. 后注册 CORS 中间件（外层）

原因:
  Starlette 的 add_middleware 使用 insert(0) 语义，
  后注册的中间件成为外层。
  
  如果 CORS 不是外层，OPTIONS 预检请求会被 JWT 中间件拦截，
  导致浏览器 CORS 检查失败。
```

### 5.3 预检（Preflight）触发条件

浏览器在以下情况发送 OPTIONS 预检：
- 请求方法不是 GET/HEAD/POST
- Content-Type 不是 `application/x-www-form-urlencoded`、`multipart/form-data`、`text/plain`
- 请求包含自定义头（如 `Authorization`）

**影响**：带 `Authorization` 头的 GET 请求（如 `/auth/info`）会触发预检。

---

## 6. 前端 Token 管理

### 6.1 自动注入（callApi）

```javascript
// api.js - callApi()
const token = getToken();
if (token) {
    options.headers['Authorization'] = `Bearer ${token}`;
}
```

所有通过 `callApi()` 的请求自动携带 JWT，调用方无需手动添加。

### 6.2 401 自动处理

```javascript
// api.js - handleResponse()
if (response.status === 401) {
    clearToken();
    throw new Error("登录已过期，请重新登录");
}
```

### 6.3 Token 存储位置

- **sessionStorage**：关闭标签页自动清除，安全性高于 localStorage
- **不使用 localStorage**：防止 XSS 持久化窃取
- **不使用 Cookie**：避免 CSRF 风险

---

## 7. 异常响应规范

### 7.1 401 响应格式

**JWT 中间件直接返回 JSONResponse**（不抛异常，避免被 ServerErrorMiddleware 转为 500）：

```json
{
  "code": 401,
  "data": null,
  "message": "未提供认证令牌"
}
```

### 7.2 所有 401 场景

| 场景 | HTTP | message |
|------|------|---------|
| 无 Authorization 头 | 401 | "未提供认证令牌" |
| Authorization 格式错误（非 Bearer） | 401 | "无效的认证头格式" |
| JWT 签名无效 | 401 | "认证失败：JWTError" |
| JWT 已过期 | 401 | "认证失败：ExpiredSignatureError" |
| JWT 载荷无 openid | 401 | "认证失败：JWTError" |

### 7.3 注意事项

- 401 响应必须包含 CORS 头（由外层 CORSMiddleware 自动添加）
- 错误 message 不暴露内部细节（如具体签名错误）
- 不在响应中返回 500（这是之前的 bug，已修复）

---

## 8. 中间件配置与顺序

### 8.1 正确配置

```python
# main.py

# 1. 先注册 JWT 中间件（会成为内层）
from middleware import jwt_auth_middleware
app.middleware("http")(jwt_auth_middleware)

# 2. 后注册 CORS 中间件（会成为外层，拦截所有 OPTIONS 预检）
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
    allow_headers=["*"],
    expose_headers=["*"],
    max_age=600,
)
```

### 8.2 为什么不能反过来

```
错误顺序（CORS 先注册）:
  CORS → JWT

  OPTIONS 预检 → CORS 处理 → 返回 200 ✓
  GET + Auth → JWT → 401 ✓

  看似正常，但:
  - OPTIONS 预检不含 Auth 头，JWT 会拒绝
  - 但因为 CORS 在最外层，它会在 JWT 之前拦截 OPTIONS
  - 实际上也能工作，但 CORS 不应该在内层

正确顺序（JWT 先注册）:
  JWT → CORS（但 Starlette insert(0) 使其反转为 CORS → JWT）
```

### 8.3 JWT 中间件必须豁免 OPTIONS

```python
# middleware.py
if request.method == "OPTIONS":
    return await call_next(request)
```

这是防御性代码。即使中间件顺序错误，也能保证 OPTIONS 不被拦截。

---

## 9. 验收清单

### 9.1 认证拦截

- [ ] 无 token 访问 `/auth/info` → HTTP 401
- [ ] 无 token 访问 `/resume/upload` → HTTP 401
- [ ] 无 token 访问 `/resume/diagnose` → HTTP 401
- [ ] 无 token 访问 `/resume/optimize` → HTTP 401
- [ ] 无效 token（随机字符串）→ HTTP 401
- [ ] 过期 token → HTTP 401
- [ ] 所有 401 响应包含 CORS 头

### 9.2 公开路径

- [ ] `GET /` → 200，无 token 可访问
- [ ] `GET /health` → 200，无 token 可访问
- [ ] `POST /auth/wechat-login` → 200，无 token 可访问
- [ ] `GET /docs` → 200，无 token 可访问
- [ ] `POST /pay/notify` → 可访问（不被 JWT 拦截）

### 9.3 CORS 预检

- [ ] `OPTIONS /auth/info` + `Origin: http://127.0.0.1:8080` → 200
- [ ] 预检响应头包含 `Access-Control-Allow-Origin`
- [ ] 预检响应头包含 `Access-Control-Allow-Headers: Authorization`
- [ ] 预检响应头包含 `Access-Control-Allow-Methods`

### 9.4 前端权限

- [ ] 无 token 时页面显示登录界面
- [ ] 有 token 时页面显示主功能区
- [ ] token 过期后 getMemberInfo 返回 401 → 前端清除 token → 显示登录界面
- [ ] 退出登录 → sessionStorage 清除 → 回到登录界面
- [ ] 浏览器标签页关闭后重开 → 需重新登录

### 9.5 架构合规

- [ ] CORS 中间件是执行链最外层
- [ ] JWT 中间件豁免 OPTIONS 请求
- [ ] 所有 401 响应不含敏感内部信息
- [ ] `EXCLUDE_PATHS` 与实际公开路径一致
- [ ] JWT 中间件不操作数据库
- [ ] JWT 中间件不含业务逻辑
