# resume_api 全局约束

> **本文档是日常快速参考（81行）。完整架构规范（宪法条款 + 系统蓝图 + ADR）见 [docs/开发-架构宪法.md](../../docs/开发-架构宪法.md)。**

## 架构边界（宪法级）
- 两层架构: `routes/` 只做参数校验(Pydantic)+调用service+返回{code,data,message}；`services/` 做业务逻辑+DB操作+第三方API
- routes 禁止: 直接操作数据库、直接调用AI、包含业务逻辑
- services 禁止: 直接处理HTTP请求参数(Request对象)
- API路径禁止 `/api/v1/` 前缀 — 直接 `/auth/` `/resume/` `/pay/`
- 所有 Python 函数必须有完整类型注解（参数+返回值）
- 函数不超过50行（不含注释），签名即契约，不依赖隐式全局状态

## 响应格式
- 标准: `{code, data, message}` — code值=HTTP状态码(如401，不是自定义码4001)
- 4个例外: `/auth/exchange` 无包装返回{access_token,token_type}；`/resume/upload` code=0无message；`/pay/create-order` 无包装；`/pay/notify` 微信格式{code:"SUCCESS",message}

## 认证中间件
- CORS最外层 → JWT内层。OPTIONS必须放行
- 中间件返回JSONResponse，不抛异常（抛异常会被Starlette转500）
- EXCLUDE_PATHS(免认证): `/auth/wechat-login`, `/auth/callback/wechat`, `/auth/exchange`, `/pay/notify`, `/docs`, `/openapi.json`, `/redoc`, `/`, `/static`
- JWT: HS256, 24h, Authorization: Bearer \<token\>, openid注入request.state.openid
- 前端token存sessionStorage(非localStorage)，关闭标签页即清除
- 前端详细规范 → [docs/开发-前端页面流程与状态管理文档.md](../../docs/开发-前端页面流程与状态管理文档.md)

## 测试模式 (TEST_MODE)
- `.env` 中 `TEST_MODE=true/false` 控制，config.py Config.TEST_MODE 读取
- TEST_MODE=true: 接受 `test_` 前缀code → openid="mock_openid_"+code[5:]；挂载 `/debug/config`
- TEST_MODE=false: `test_` 前缀code返回403；`/debug/config` 不可访问(404)；异常详情不暴露
- 前端本地测试UI仅在 localhost/127.0.0.1 显示
- 生产上线: TEST_MODE=false, 删除前端testLoginArea HTML块和 `pages/index.js` 测试登录代码
- 配置详细规范 → [docs/配置-环境变量与配置说明文档.md](../../docs/配置-环境变量与配置说明文档.md)

## 数据库
- 库: resume_ai, utf8mb4, InnoDB, 连接池5-20(默认)
- members表: openid(PK), member_type('free'/'paid'), diagnose_remain, optimize_remain, version
- orders表: id(PK), out_trade_no(UNIQUE,≤32字符), status('pending'/'paid'), amount(分), plan, times
- resume_snapshots表: id(PK), openid(UNIQUE), resume_text(TEXT), job_description, diagnose_result(JSON)
- user_feedback表: id(PK), openid, feedback_type(ENUM: diagnose/optimize/interview), rating(TINYINT: 1/-1), comment
- ⚠️ 没有 is_member 字段 → 用 member_type !== 'free' 判断付费
- ⚠️ orders.status 只有 pending/paid，没有 FAILED/NOTPAY/SUCCESS
- ⚠️ resume_snapshots 每次诊断新增一条(INSERT)，不做版本覆盖，简历上传时已清洗无需额外脱敏
- 新用户 INSERT ... ON DUPLICATE KEY UPDATE(不更新次数，防止重复赠送5次诊断)
- AI调用期间必须释放数据库连接: 预检查→commit→close_cursor→close_connection→调AI→重连→扣减
- 同一方法内多次 get_connection() 禁止覆盖 conn 变量，先用先关
- 简单扣减: UPDATE ... SET field=field-1 WHERE openid=? AND field>0 (MVP无乐观锁)
- 支付回调: SELECT FOR UPDATE行锁 + 幂等检查(已paid且transaction_id相同→直接返回成功)

## AI 调用
- 入口: `services/resume.py` 内部 ResumeService → QwenService → AsyncResumeOptimizer
- 诊断: stream=False, enable_thinking=True(思考模式，非流式，等待完整JSON)，超时120s
- 优化: stream=True(SSE流式，逐块推送)，超时180s，心跳30s
- 面试题: stream=True, enable_thinking=False(关思考模式降延迟)，SSE逐题推送，心跳30s
- 面试题不扣次数，仅需JWT鉴权
- 诊断AI返回字段: matching_keywords, missing_keywords, dimensions, overall(字符串), summary (⚠️没有matching_rate/strengths/weaknesses字段)
- 优化version参数: 只接受A/B/C(大小写均可)
- Prompt: `prompts/*.txt` 纯文本，通过 open().read() 加载，模板变量 {{job_description}} {{resume_text}} {{version}} {{fix_list}}
- 详细规范 → [docs/需求-AI简历诊断.md](../../docs/需求-AI简历诊断.md)
- 面试题详细规范 → [docs/需求-面试辅导Hub改版.md](../../docs/需求-面试辅导Hub改版.md)

## 文件上传 & 简历缓存
- 支持: PDF/DOCX，不支持.doc，≤5MB
- 简历缓存: 内存字典(services/resume.py内部管理)，不落磁盘，TTL=30min
- get() 必须校验openid归属(防越权)，优化完成后主动delete()
- 详细规范 → [docs/需求-简历上传.md](../../docs/需求-简历上传.md)

## 支付
- 套餐: config.py PACKAGES，仅2个(ID=1基础¥10, ID=2高级¥20)
- 金额单位: 分(1000=¥10)
- 订单号: ORDER+openid_hash8+timestamp+6randomhex, ≤32字符
- 微信支付API v3: Native扫码, 回调验签(AES-GCM解密), wechatpayv3 SDK
- SSE支付事件: 连接10分钟超时，心跳30s，收到paid事件→前端关连接→调GET /auth/info刷新次数
- 详细规范 → [docs/需求-支付.md](../../docs/需求-支付.md)

## 安全底线
- 密钥从环境变量读取，缺失启动报错(Config.validate())
- SQL 100%参数化(%s)，动态字段名白名单校验(ALLOWED_FIELDS)
- 日志脱敏: openid前6位+***, token只记长度, 简历只记长度
- 用户身份从认证上下文获取(request.state.openid)，禁止前端传入
- 证书权限600，.env不提交Git
- 金额用Decimal(或直接用分/整数)，不用float
- 异常处理详细规范 → [docs/开发-异常处理与错误码规范文档.md](../../docs/开发-异常处理与错误码规范文档.md)
