// 自动检测 baseUrl：开发环境用本地 8000，生产环境用同域
const baseUrl = (() => {
    if (location.hostname === 'localhost' || location.hostname === '127.0.0.1') {
        return 'http://127.0.0.1:8000';
    }
    return location.protocol + '//' + location.hostname;
})();

// sessionStorage keys
const KEYS = { TOKEN: 'access_token' };

// 统一的 API 封装函数
/**
 * 作用：统一处理所有 API 请求，包含参数校验、错误处理、错误上报
 * 条件或者场景：所有 API 调用必须通过此函数，禁止直接使用 fetch
 * 禁止：禁止绕过此函数直接调用 fetch，禁止忽略错误处理
 *
 * @param {string} endpoint - API 端点路径（必须以 / 开头）
 * @param {Object} options - fetch 配置选项
 * @returns {Promise<any>} - 返回 API 响应数据
 */
export async function callApi(endpoint, options = {}) {
    if (!endpoint) {
        throw new Error('Endpoint 不能为空');
    }
    if (!endpoint.startsWith('/')) {
        throw new Error('Endpoint 必须以 / 开头');
    }
    
    // 自动添加 token
    const token = getToken();
    if (token) {
        if (!options.headers) {
            options.headers = {};
        }
        options.headers['Authorization'] = `Bearer ${token}`;
        console.log('[API-DEBUG] callApi() 自动添加Authorization头:', {
            endpoint: endpoint,
            tokenExists: !!token,
            tokenLength: token.length,
            hasAuthHeader: !!options.headers['Authorization']
        });
    } else {
        console.log('[API-DEBUG] callApi() 未找到token，endpoint:', endpoint);
    }
    
    const fullUrl = baseUrl + endpoint;
    console.log('[API-DEBUG] callApi() 发起请求:', {
        fullUrl: fullUrl,
        method: options.method || 'GET',
        headers: options.headers ? Object.keys(options.headers) : [],
        bodyLength: options.body ? options.body.length : 0
    });

    try {
        const response = await fetch(fullUrl, options);
        const data = await handleResponse(response);
        return data;
    } catch (error) {
        console.error('[API] fetch失败:', fullUrl, error.message);
        throw error;
    }
}

// 获取存储的token
/**
 * 作用：从sessionStorage获取JWT访问令牌
 * 条件或者场景：任何需要认证的API调用前调用，用户必须已登录且令牌未过期
 * 禁止：禁止将令牌存储在其他地方（如localStorage），禁止记录完整令牌到日志
 */
export function getToken() {
    return sessionStorage.getItem(KEYS.TOKEN);
}

// 保存token
/**
 * 作用：保存JWT令牌到sessionStorage（统一入口）
 * 条件或者场景：微信登录成功后调用，前端重定向后也调用此函数
 * 禁止：禁止在多个地方直接操作sessionStorage，禁止存储不安全的token
 */
export function setToken(token) {
    sessionStorage.setItem(KEYS.TOKEN, token);
}

// 清除token（登出，但我们不做登出功能）
/**
 * 作用：清除sessionStorage中的JWT令牌（模拟登出）
 * 条件或者场景：令牌过期（401）或用户主动退出时调用
 * 禁止：禁止不清除令牌就直接重试，禁止在其他地方手动操作sessionStorage
 */
export function clearToken() {
    sessionStorage.removeItem(KEYS.TOKEN);
}

// 处理响应，自动抛出错误
/**
 * 作用：统一处理HTTP响应，自动处理错误和令牌过期
 * 条件或者场景：所有fetch请求的响应必须通过此函数处理
 * 禁止：禁止直接使用response.json()而不经过错误处理，禁止忽略401状态码
 */
async function handleResponse(response) {
    const data = await response.json();
    
    if (!response.ok) {
        // 如果是 401，可能 token 过期，抛出错误让调用者处理
        if (response.status === 401) {
            clearToken();
            throw new Error("登录已过期，请重新登录");
        }
        
        // 处理不同类型的错误信息
        let errorMessage = "请求失败";
        if (data.detail) {
            // detail 可能是字符串或对象
            errorMessage = typeof data.detail === 'string' 
                ? data.detail 
                : JSON.stringify(data.detail);
        } else if (data.message) {
            errorMessage = typeof data.message === 'string' 
                ? data.message 
                : JSON.stringify(data.message);
        } else if (data.error) {
            errorMessage = typeof data.error === 'string' 
                ? data.error 
                : JSON.stringify(data.error);
        }
        
        console.error('[HANDLE_RESPONSE_ERROR] 响应错误:', {
            status: response.status,
            statusText: response.statusText,
            data: data,
            errorMessage: errorMessage
        });
        
        throw new Error(errorMessage);
    }
    
    return data;
}

// ---------- 微信登录 ----------
/**
 * 作用：微信OAuth2登录，通过授权码换取JWT令牌
 * 条件或者场景：用户通过微信扫码或小程序授权后调用，必须携带有效的微信授权码
 * 禁止：禁止在生产环境使用测试AppID，禁止记录完整的授权码到日志
 */
export async function wechatLogin(code) {
    // 参数校验
    if (!code || typeof code !== 'string') {
        const error = new Error('授权码不能为空且必须为字符串');
        throw error;
    }
    
    const url = `/auth/wechat-login`;
    
    const data = await callApi(url, {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({code: code})
    });
    
    if (!data.data || !data.data.token) {
        throw new Error('登录失败：未收到有效的访问令牌');
    }
    
    setToken(data.data.token);
    return data;
}


/**
 * 作用：使用一次性认证code换取JWT令牌
 * 条件或者场景：前端从微信回调获取到auth_code后调用
 * 禁止：禁止多次使用同一个code，禁止在生产环境中记录完整code
 */
export async function exchangeAuthCode(code) {
    // 参数校验
    if (!code || typeof code !== 'string') {
        const error = new Error('认证code不能为空且必须为字符串');
        throw error;
    }
    
    const url = `/auth/exchange`;
    
    const data = await callApi(url, {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({code: code})
    });
    
    if (!data.access_token) {
        throw new Error('token交换失败：未收到有效的访问令牌');
    }
    
    setToken(data.access_token);
    return data;
}





// ---------- 获取会员信息 ----------
/**
 * 作用：获取当前登录用户的会员信息（诊断/优化剩余次数）
 * 条件或者场景：用户登录后任何页面初始化时调用，必须携带有效的JWT令牌
 * 禁止：禁止缓存会员信息时间过长（前端最多缓存60秒），禁止在令牌过期时重试
 */
export async function getMemberInfo() {
    console.log('[MEMBER-DEBUG] getMemberInfo() 开始执行');
    const timestamp = new Date().getTime();
    const url = `/auth/info?t=${timestamp}`;
    
    const result = await callApi(url, { });

    console.log('[MEMBER-DEBUG] getMemberInfo() 返回结果:', {
        success: !!result,
        hasData: !!result
    });

    return result.data || result;
}

// ---------- 上传简历 ----------
/**
 * 作用：上传简历文件到服务器进行解析和清洗
 * 条件或者场景：用户选择PDF或Word简历文件后调用，文件大小不超过5MB，格式符合要求
 * 禁止：禁止上传非文档类型的文件，禁止在上传过程中重复提交，禁止在前端存储原始简历文件
 */
export async function uploadResume(file) {
    // 参数校验
    if (!file) {
        const error = new Error('文件不能为空');
        throw error;
    }
    
    if (!(file instanceof File)) {
        const error = new Error('必须是 File 类型');
        throw error;
    }
    
    console.log('[UPLOAD-DEBUG] 开始上传简历文件:', {
        filename: file.name,
        size: file.size,
        type: file.type,
        timestamp: new Date().toISOString()
    })
    
    const formData = new FormData()
    formData.append("file", file)
    
    console.log('[UPLOAD-DEBUG] FormData创建完成，准备调用API')
    
    try {
        const data = await callApi('/resume/upload', {
            method: "POST",
            body: formData
        })
        
        console.log('[UPLOAD-DEBUG] 上传成功，响应数据:', {
            success: data.code === 0,
            cleaned_text_length: data.data.cleaned_text ? data.data.cleaned_text.length : 0,
            message: data.message,
            timestamp: new Date().toISOString()
        })
        
        return data.data.cleaned_text
    } catch (error) {
        console.error('[UPLOAD-DEBUG] 上传失败:', {
            error: error.message,
            errorStack: error.stack,
            timestamp: new Date().toISOString()
        })
        throw error
    }
}

// ---------- 简历诊断 ----------
/**
 * 作用：提交简历文本和岗位描述进行AI诊断分析
 * 条件或者场景：用户必须至少有一次诊断次数（diagnose_remain > 0），岗位描述至少20字
 * 禁止：禁止在流式模式下调用此接口（诊断必须使用非流式），禁止重复提交相同内容
 */
export async function diagnoseResume(jobDesc, resumeText) {
    // 参数校验
    if (!jobDesc || typeof jobDesc !== 'string') {
        const error = new Error('岗位描述不能为空且必须为字符串');
        throw error;
    }
    
    if (!resumeText || typeof resumeText !== 'string') {
        const error = new Error('简历文本不能为空且必须为字符串');
        throw error;
    }
    
    console.log('[DIAGNOSE-DEBUG] 开始简历诊断:', {
        jobDesc_length: jobDesc.length,
        resumeText_length: resumeText.length,
        timestamp: new Date().toISOString()
    })
    
    try {
        const requestBody = JSON.stringify({
            job_description: jobDesc,
            resume_text: resumeText
        });
        console.log('[DIAGNOSE-DEBUG] 请求体内容:', {
            jobDesc_length: jobDesc.length,
            resumeText_length: resumeText.length,
            body_length: requestBody.length,
            body_first_500: requestBody.substring(0, 500)
        });
        const data = await callApi('/resume/diagnose', {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: requestBody
        })
        
        console.log('[DIAGNOSE-DEBUG] 诊断成功，响应数据:', {
            data_keys: Object.keys(data),
            diagnose_result_exists: !!data.data,
            diagnose_remain: data.data?.diagnose_remain,
            diagnose_result_dimensions_count: data.data?.diagnose_result?.dimensions?.length,
            timestamp: new Date().toISOString()
        })
        
        return data.data;  // 返回 { diagnose_result, diagnose_remain }
    } catch (error) {
        console.error('[DIAGNOSE-DEBUG] 诊断失败:', {
            error: error.message,
            errorStack: error.stack,
            timestamp: new Date().toISOString()
        })
        throw error
    }
}

// ---------- 查询订单状态 ----------
/**
 * 作用：查询微信支付订单的当前状态
 * 条件或者场景：支付页面轮询或用户主动查询时调用，必须携带有效的订单号
 * 禁止：禁止频繁轮询（间隔应≥3秒），禁止查询非当前用户的订单
 */
export async function queryOrder(outTradeNo) {
    // 参数校验
    if (!outTradeNo || typeof outTradeNo !== 'string') {
        const error = new Error('订单号不能为空且必须为字符串');
        throw error;
    }
    
    return await callApi(`/pay/order-status/${outTradeNo}`, {
        headers: {}
    });
}


// ---------- 创建订单（支付） ----------
/**
 * 作用：创建微信支付订单并获取支付二维码
 * 条件或者场景：用户选择优化套餐后调用，套餐类型必须为有效的plan值
 * 禁止：禁止创建重复订单（同一用户同一套餐），禁止在前端生成支付参数
 */
export async function createOrder(plan) {
    // 参数校验
    if (!plan && plan !== 1 && plan !== 2) {
        const error = new Error('套餐类型不能为空');
        throw error;
    }
    
    const data = await callApi('/pay/create-order', {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({plan: plan})
    });
    
    // 保持向后兼容，添加 order_no 字段
    data.order_no = data.out_trade_no;
    return data;  // 返回 { qr_code_url, out_trade_no, amount, plan, order_no }
}



// ---------- 简历优化（流式） ----------
/**
 * 作用：流式调用AI简历优化服务，实时返回优化结果
 * 条件或者场景：用户必须至少有一次优化次数（optimize_remain > 0），必须使用stream=true参数
 * 禁止：禁止在非流式模式下调用此接口，禁止在流式过程中中断连接后重试（会重复扣减）
 */
export async function optimizeResumeStream(resumeText, version = "A", jobDescription = "", fixList = null, onData, onComplete, onError) {
    // 参数校验
    if (!resumeText || typeof resumeText !== 'string') {
        const error = new Error('简历文本不能为空且必须为字符串');
        onError(error);
        return;
    }
    
    if (typeof version !== 'string') {
        const error = new Error('版本号必须为字符串');
        onError(error);
        return;
    }
    
    if (typeof onData !== 'function') {
        const error = new Error('onData 必须是函数');
        onError(error);
        return;
    }
    
    if (typeof onComplete !== 'function') {
        const error = new Error('onComplete 必须是函数');
        onError(error);
        return;
    }
    
    if (typeof onError !== 'function') {
        const error = new Error('onError 必须是函数');
        onError(error);
        return;
    }
    
    try {
        const response = await fetch(`${baseUrl}/resume/optimize`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "Authorization": `Bearer ${getToken()}`
            },
            body: JSON.stringify({
                resume_text: resumeText,
                version: version,
                stream: true,
                job_description: jobDescription,
                fix_list: fixList
            })
        });
        
        if (!response.ok) {
            let message = `HTTP error! status: ${response.status}`;
            try {
                const errorBody = await response.json();
                if (errorBody.message) {
                    message = errorBody.message;
                } else if (errorBody.detail) {
                    message = typeof errorBody.detail === 'string' ? errorBody.detail : JSON.stringify(errorBody.detail);
                }
            } catch (_) {
                // response body is not JSON, use default message
            }
            const error = new Error(message);
            onError(error);
            return;
        }
        
        const reader = response.body.getReader();
        let buffer = '';
        let chunkCount = 0;
        let receivedDoneEvent = false;
        
        console.log('开始读取流式响应...');
        
        while (true) {
            const { done, value } = await reader.read();
            
            if (done) {
                console.log('流式响应读取完成');
                if (!receivedDoneEvent) {
                    console.warn('流结束但未收到 done 事件，视为异常结束');
                    onError(new Error('AI优化服务连接异常断开'));
                }
                break;
            }
            
            chunkCount++;
            const rawChunk = new TextDecoder('utf-8').decode(value);
            console.log(`收到第${chunkCount}个原始块，长度: ${rawChunk.length}，内容: ${rawChunk.substring(0, 100)}${rawChunk.length > 100 ? '...' : ''}`);
            buffer += rawChunk;
            
            // 处理 SSE 格式的数据
            const lines = buffer.split('\n');
            buffer = lines.pop(); // 保留最后不完整的行
            
            for (const line of lines) {
                if (line.startsWith('data: ')) {
                    const dataStr = line.slice(6);
                    if (dataStr) {
                        console.log('解析到SSE数据行:', line.substring(0, 100));
                        try {
                            const data = JSON.parse(dataStr);
                            console.log('解析JSON成功，数据内容:', data);
                            
                            // 处理错误（向后兼容旧格式）
                            if (data.error) {
                                console.error('收到错误数据:', data.error);
                                onError(new Error(data.error));
                                return;
                            }

                            // 处理事件格式
                            if (data.event === 'chunk') {
                                console.log('收到chunk事件，内容长度:', data.optimized_text ? data.optimized_text.length : 0);
                                onData(data);
                                continue;
                            }

                            if (data.event === 'done') {
                                console.log('收到完成事件，剩余次数:', data.optimize_remain);
                                receivedDoneEvent = true;
                                onComplete(data.optimize_remain);
                                return;
                            }

                            if (data.event === 'error') {
                                console.error('收到错误事件:', data.message);
                                onError(new Error(data.message));
                                return;
                            }

                            if (data.event === 'heartbeat') {
                                console.log('收到心跳事件，忽略');
                                continue;
                            }

                            // 向后兼容旧格式的结束信号
                            if (data.end) {
                                console.log('收到结束信号（旧格式），剩余次数:', data.optimize_remain);
                                receivedDoneEvent = true;
                                onComplete(data.optimize_remain);
                                return;
                            }

                            // 确保数据有内容字段才调用onData（向后兼容）
                            if (data.optimized_text || data.content || data.text || data.chunk) {
                                console.log('调用onData回调（旧格式），数据字段:', Object.keys(data));
                                onData(data);
                            } else if (typeof data === 'string') {
                                // 如果data本身就是字符串
                                onData({ content: data });
                            } else {
                                console.warn('收到无内容的数据:', data);
                            }
                        } catch (e) {
                            console.error('JSON解析错误:', e, '原始数据:', dataStr);
                            onError(e);
                            return;
                        }
                    }
                }
            }
        }
    } catch (error) {
        console.error('流式优化请求失败:', error);
        onError(error);
    }
}

// ---------- AI 面试题生成 ----------
/**
 * 作用：根据简历文本和目标岗位，调用 AI 生成 6 道个性化面试题
 * 条件或者场景：用户在 interview-hub 页面且已登录，sessionStorage 中有 resumeText 和 jobDescription
 * 禁止：禁止在未登录状态下调用，禁止频繁调用（每次会消耗 AI token）
 */
export async function fetchInterviewQuestionsStream(resumeText, jobDescription, onQuestion, onComplete, onError) {
    if (!resumeText || typeof resumeText !== 'string') {
        onError(new Error('简历文本不能为空'));
        return;
    }
    if (!jobDescription || typeof jobDescription !== 'string') {
        onError(new Error('岗位描述不能为空'));
        return;
    }
    if (resumeText.length < 100) {
        onError(new Error('简历文本过短（最少100字）'));
        return;
    }
    if (jobDescription.length < 20) {
        onError(new Error('岗位描述过短（最少20字）'));
        return;
    }

    try {
        const response = await fetch(`${baseUrl}/resume/interview-questions`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${getToken()}`
            },
            body: JSON.stringify({ resume_text: resumeText, job_description: jobDescription })
        });

        if (!response.ok) {
            let message = `HTTP ${response.status}`;
            try {
                const err = await response.json();
                message = err.message || err.detail || message;
            } catch (_) {}
            onError(new Error(message));
            return;
        }

        const reader = response.body.getReader();
        let buffer = '';
        let questionCount = 0;

        while (true) {
            const { done, value } = await reader.read();
            if (done) break;

            buffer += new TextDecoder('utf-8').decode(value);
            const lines = buffer.split('\n');
            buffer = lines.pop();

            for (const line of lines) {
                if (!line.startsWith('data: ')) continue;
                const dataStr = line.slice(6);
                if (!dataStr) continue;

                try {
                    const data = JSON.parse(dataStr);
                    if (data.event === 'question' || data.q) {
                        questionCount++;
                        onQuestion(data);
                    } else if (data.event === 'complete') {
                        onComplete(questionCount);
                        return;
                    }
                } catch (_) {}
            }
        }
        onComplete(questionCount);
    } catch (e) {
        onError(e);
    }
}

// 保留同步版本作为备选（向后兼容）
export async function fetchInterviewQuestions(resumeText, jobDescription) {
    return new Promise((resolve, reject) => {
        const questions = [];
        fetchInterviewQuestionsStream(
            resumeText, jobDescription,
            (q) => questions.push(q),
            () => resolve(questions),
            (e) => reject(e)
        );
    });
}

export async function submitFeedback(type, rating, comment) {
    const body = { feedback_type: type, rating };
    if (comment) body.comment = comment;
    return callApi('/resume/feedback', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(body)
    });
}

// 导出baseUrl供其他模块使用
export { baseUrl };


