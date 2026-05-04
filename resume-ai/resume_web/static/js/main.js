/**
 * 主JS文件 - 整合所有页面功能
 * 
 * 【文件作用】
 * - 整合所有页面的功能逻辑
 * - 处理微信登录和用户认证
 * - 实现简历上传、诊断和优化流程
 * - 管理页面间的跳转和状态
 * 
 * 【方法列表】
 * - init(): 页面初始化函数
 * - initIndexPage(): 首页初始化
 * - initDiagnosePage(): 诊断页面初始化
 * - initOptimizationPage(): 优化页面初始化
 * - initPaymentPage(): 支付页面初始化
 * - checkLogin(): 检查登录状态
 * - handleWechatCallback(): 处理微信登录回调
 * - updateCharCount(): 字符计数更新
 * - updateGenerateButton(): 更新生成按钮状态
 * - handleFile(): 文件验证与显示
 * - startDiagnosisProcess(): 启动诊断流程
 * - renderDiagnoseResult(): 渲染诊断结果
 * 
 * 【调用示例】
 * ```javascript
 * // 页面加载时自动初始化
 * window.addEventListener('DOMContentLoaded', init);
 * 
 * // 手动调用登录检查
 * checkLogin().then(() => {
 *   console.log('登录状态检查完成');
 * });
 * ```
 * 
 * 【调用方】
 * - 浏览器：页面加载时自动调用
 * - 其他JS文件：通过导入使用相关功能
 * 
 * 【核心功能】
 * - 页面初始化与路由
 * - 微信登录与认证
 * - 简历上传与处理
 * - 诊断与优化流程
 * - 支付流程管理
 * 
 * 【依赖项】
 * - ./api.js: API调用封装
 * - ./components.js: 通用组件
 * - Font Awesome: 图标库
 * 
 * 【配置项】
 * - 无特殊配置项，依赖api.js中的baseUrl配置
 */

// 导入API函数和基础URL
import {
    getToken,
    setToken,
    clearToken,
    wechatLogin,
    exchangeAuthCode,
    getMemberInfo,
    uploadResume,
    diagnoseResume,
    createOrder,
    optimizeResumeStream,
    queryOrder,
    baseUrl
} from './api.js';

// 导入通用组件
import {
    renderFooterInfo,
    showError,
    showSuccess,
    showConfirm,
    getQueryParam
} from './components.js';

// 全局变量
let currentPage = window.location.pathname.split('/').pop() || 'index.html';

// 页面初始化
function init() {
    switch (currentPage) {
        case 'index.html':
            initIndexPage();
            break;
        case 'diagnose.html':
            initDiagnosePage();
            break;
        case 'optimization.html':
            initOptimizationPage();
            break;
        case 'payment.html':
            initPaymentPage();
            break;
        case 'payok.html':
            // payok.html has its own inline initialization script
            break;
    }
}

// 首页初始化
function initIndexPage() {
    console.log('[JWT-DEBUG] initIndexPage() 页面初始化开始', {
        currentPath: window.location.pathname,
        fullURL: window.location.href,
        sessionStorageKeys: Object.keys(sessionStorage),
        hasAccessToken: !!sessionStorage.getItem('access_token')
    });
    
    // 检查登录状态
    async function checkLogin() {
        console.log('[JWT-DEBUG] checkLogin() 开始执行');
        const token = getToken();
        console.log('[JWT-DEBUG] checkLogin() token检查结果:', {
            tokenExists: token !== null,
            tokenLength: token ? token.length : 0,
            tokenPrefix: token ? token.substring(0, 20) + '...' : 'null'
        });
        
        if (token) {
            try {
                console.log('[JWT-DEBUG] checkLogin() token存在，尝试获取会员信息');
                const info = await getMemberInfo();
                console.log('[JWT-DEBUG] checkLogin() 获取会员信息成功:', {
                    member_type: info.member_type,
                    diagnose_remain: info.diagnose_remain,
                    optimize_remain: info.optimize_remain,
                    version: info.version
                });
                
                document.getElementById('loginSection').style.display = 'none';
                document.getElementById('uploadSection').style.display = 'block';
                document.getElementById('memberBadge').style.display = 'flex';
                document.getElementById('memberBadgeText').textContent = `${info.member_type === 'paid' ? '付费会员' : '免费会员'} · 剩余诊断${info.diagnose_remain}次`;
                
                console.log('[JWT-DEBUG] checkLogin() 登录状态更新完成:', {
                    loginSectionHidden: true,
                    uploadSectionVisible: true,
                    memberBadgeText: document.getElementById('memberBadgeText').textContent
                });
            } catch (e) {
                console.error('[JWT-DEBUG] checkLogin() 获取会员信息失败:', e.message, e);
                console.log('[JWT-DEBUG] checkLogin() 清除sessionStorage中的token');
                clearToken();
                showLogin();
            }
        } else {
            console.log('[JWT-DEBUG] checkLogin() token不存在，显示登录界面');
            showLogin();
        }
    }

    // 显示登录界面
    function showLogin() {
        document.getElementById('loginSection').style.display = 'block';
        document.getElementById('uploadSection').style.display = 'none';
        document.getElementById('memberBadge').style.display = 'none';
    }

    // 处理微信登录回调（支持多种认证参数）
    async function handleWechatCallback() {
        console.log('[JWT-DEBUG] handleWechatCallback() 开始执行');
        const token = getQueryParam('token');        // 直接从URL获取JWT令牌（旧方案）
        const code = getQueryParam('code');          // 微信授权码（备用方案）
        const authCode = getQueryParam('auth_code'); // 一次性安全认证code（新方案）
        
        console.log('[JWT-DEBUG] handleWechatCallback() URL参数检查:', {
            hasToken: !!token,
            tokenLength: token ? token.length : 0,
            hasCode: !!code,
            codeLength: code ? code.length : 0,
            hasAuthCode: !!authCode,
            authCodeLength: authCode ? authCode.length : 0,
            currentURL: window.location.href
        });
        
        // 优先级1：使用auth_code参数进行token交换（新安全方案）
        if (authCode) {
            try {
                console.log('[JWT-DEBUG] handleWechatCallback() 使用auth_code参数进行token交换');
                console.log('[JWT-DEBUG] handleWechatCallback() auth_code前缀:', authCode.substring(0, 20) + '...');
                
                // 交换auth_code获取token
                await exchangeAuthCode(authCode);
                console.log('[JWT-DEBUG] handleWechatCallback() token交换成功，清除URL参数');
                
                // 清除URL参数，避免浏览器历史记录泄露
                window.history.replaceState({}, document.title, window.location.pathname);
                
                // 检查登录状态
                await checkLogin();
                showSuccess('登录成功');
                return;
            } catch (e) {
                console.error('[JWT-DEBUG] handleWechatCallback() auth_code处理失败:', e.message, e);
                showError('登录失败：' + e.message);
                return;
            }
        }
        
        // 优先级2：使用token参数直接登录（旧方案）
        if (token) {
            try {
                console.log('[JWT-DEBUG] handleWechatCallback() 使用token参数直接登录');
                console.log('[JWT-DEBUG] handleWechatCallback() token前缀:', token.substring(0, 30) + '...');
                
                // URL解码token（后端进行了URL编码）
                const decodedToken = decodeURIComponent(token);
                
                // 保存到sessionStorage
                setToken(decodedToken);
                console.log('[JWT-DEBUG] handleWechatCallback() token保存成功，清除URL参数');
                
                // 清除URL参数，避免浏览器历史记录泄露
                window.history.replaceState({}, document.title, window.location.pathname);
                
                // 检查登录状态
                await checkLogin();
                showSuccess('登录成功');
                return;
            } catch (e) {
                console.error('[JWT-DEBUG] handleWechatCallback() token处理失败:', e.message, e);
                showError('登录失败：' + e.message);
                return;
            }
        }
        
        // 优先级3：使用微信授权码登录（备用方案）
        if (code) {
            try {
                console.log('[JWT-DEBUG] handleWechatCallback() 使用code参数进行微信登录（备用方案）');
                await wechatLogin(code);
                console.log('[JWT-DEBUG] handleWechatCallback() 微信登录成功，清除URL参数');
                window.history.replaceState({}, document.title, window.location.pathname);
                await checkLogin();
                return;
            } catch (e) {
                console.error('[JWT-DEBUG] handleWechatCallback() 微信登录失败:', e.message, e);
                showError('微信登录失败：' + e.message);
                return;
            }
        }
        
        // 无相关参数
        console.log('[JWT-DEBUG] handleWechatCallback() 无认证参数，跳过回调处理');
    }

    // 字符计数更新
    function updateCharCount() {
        const jobDesc = document.getElementById('jobDesc');
        const charCount = document.getElementById('charCount');
        const maxLength = 500;
        const length = jobDesc.value.trim().length;

        if (length > maxLength) {
            jobDesc.value = jobDesc.value.substring(0, maxLength);
            showError(`岗位描述不能超过${maxLength}字，已自动截断`);
        }

        charCount.textContent = `${Math.min(length, maxLength)}/${maxLength} 字符`;

        if (length < 20) {
            charCount.className = 'char-count error';
        } else {
            charCount.className = 'char-count';
        }

        updateGenerateButton();
    }

    // 更新生成按钮状态
    function updateGenerateButton() {
        const jobDesc = document.getElementById('jobDesc');
        const uploadBtn = document.getElementById('uploadBtn');
        const jdLength = jobDesc.value.trim().length;
        const isValid = jdLength >= 20 && fileUploaded;

        uploadBtn.disabled = !isValid;

        if (!isValid) {
            uploadBtn.title = jdLength < 20
                ? '请填写至少20字的岗位描述'
                : '请上传简历文件';
        } else {
            uploadBtn.title = '点击生成智能诊断报告';
        }
    }

    // 拖拽上传功能
    function handleDragOver(e) {
        e.preventDefault();
        uploadArea.classList.add('dragover');
    }

    function handleDragLeave(e) {
        e.preventDefault();
        uploadArea.classList.remove('dragover');
    }

    function handleDrop(e) {
        e.preventDefault();
        uploadArea.classList.remove('dragover');
        const files = e.dataTransfer.files;
        if (files.length > 0) {
            handleFile(files[0]);
        }
    }

    // 文件选择处理
    function handleFileSelect(e) {
        const file = e.target.files[0];
        if (file) {
            handleFile(file);
        }
    }

    // 文件验证与显示
    function handleFile(file) {
        const validTypes = [
            'application/pdf',
            'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
        ];
        if (!validTypes.includes(file.type)) {
            showUploadError('请上传PDF或Word文档格式的文件');
            return;
        }

        const maxSize = 5 * 1024 * 1024;
        if (file.size > maxSize) {
            showUploadError('文件大小超过5MB限制，请压缩后重新上传');
            return;
        }

        showUploadSuccess(file);
        currentFile = file;
        fileUploaded = true;
        updateGenerateButton();
    }

    // 上传成功状态显示
    function showUploadSuccess(file) {
        const uploadArea = document.getElementById('uploadArea');
        const uploadStatus = document.getElementById('uploadStatus');
        const fileSize = (file.size / 1024).toFixed(1);

        uploadArea.style.display = 'none';
        uploadStatus.innerHTML = `
            <div class="upload-success">
                <i class="fas fa-check-circle upload-success-icon"></i>
                <div class="upload-success-info">
                    <div class="upload-success-filename">${file.name}</div>
                    <div class="upload-success-filesize">${fileSize} KB · ${file.type.includes('pdf') ? 'PDF文档' : 'Word文档'}</div>
                </div>
                <button class="reupload-btn" id="reuploadBtn">
                    <i class="fas fa-sync-alt"></i> 重新上传
                </button>
            </div>
        `;

        document.getElementById('reuploadBtn').addEventListener('click', () => {
            document.getElementById('resumeFile').value = '';
            uploadArea.style.display = 'block';
            uploadStatus.innerHTML = '';
            fileUploaded = false;
            currentFile = null;
            updateGenerateButton();
        });
    }

    // 上传错误提示
    function showUploadError(message) {
        const uploadStatus = document.getElementById('uploadStatus');
        uploadStatus.innerHTML = `
            <div style="background: rgba(239, 68, 68, 0.1); color: #EF4444; padding: 12px 16px; border-radius: 8px; margin-top: 12px; display: flex; align-items: center; gap: 10px;">
                <i class="fas fa-exclamation-circle"></i>
                <span>${message}</span>
            </div>
        `;

        setTimeout(() => {
            uploadStatus.innerHTML = '';
        }, 8000);
    }

    // 清空所有内容
    async function clearAll() {
        if (await showConfirm('确定要清空所有输入内容吗？')) {
            document.getElementById('jobDesc').value = '';
            document.getElementById('resumeFile').value = '';
            document.getElementById('uploadArea').style.display = 'block';
            document.getElementById('uploadStatus').innerHTML = '';
            fileUploaded = false;
            currentFile = null;
            updateCharCount();
            updateGenerateButton();
        }
    }

    // 退出登录
    async function logout() {
        if (await showConfirm('确定要退出登录吗？')) {
            clearToken();
            sessionStorage.clear();
            window.location.href = 'index.html';
        }
    }

    // 创建诊断进度模态框
    function createDiagnosisModal() {
        const modal = document.createElement('div');
        modal.id = 'diagnosisModal';
        modal.style.cssText = `
            position: fixed;
            top: 0;
            left: 0;
            right: 0;
            bottom: 0;
            background: rgba(0,0,0,0.7);
            display: flex;
            align-items: center;
            justify-content: center;
            z-index: 1000;
            animation: fadeIn 0.3s ease;
        `;
        
        modal.innerHTML = `
            <div class="diag-card">
                <div class="diag-header">
                    <div class="diag-spinner">
                        <span class="diag-dot-bounce"></span>
                        <span class="diag-dot-bounce"></span>
                        <span class="diag-dot-bounce"></span>
                    </div>
                    <h2>AI 诊断中</h2>
                    <p>正在逐项分析，预计 30-60 秒</p>
                </div>

                <div class="diag-bar-wrap">
                    <div class="diag-bar-track">
                        <div id="progressBar" class="diag-bar-fill"></div>
                    </div>
                    <div class="diag-bar-info">
                        <span id="progressPercentage">5%</span>
                        <span class="diag-sep">·</span>
                        <span>已用时</span>
                        <span id="countdown">—</span>
                    </div>
                </div>

                <div id="diagnosisSteps" class="diag-steps">
                    <div class="step-item" data-step="1">
                        <div class="step-indicator"><span class="step-icon-svg">📄</span></div>
                        <div class="step-body"><span class="step-label">简历解析</span></div>
                    </div>
                    <div class="step-item" data-step="2">
                        <div class="step-indicator"><span class="step-badge">P0</span></div>
                        <div class="step-body"><span class="step-label">内容完整性</span></div>
                    </div>
                    <div class="step-item" data-step="3">
                        <div class="step-indicator"><span class="step-badge">P1</span></div>
                        <div class="step-body"><span class="step-label">技能匹配度</span></div>
                    </div>
                    <div class="step-item" data-step="4">
                        <div class="step-indicator"><span class="step-badge">P0</span></div>
                        <div class="step-body"><span class="step-label">经验说服力</span></div>
                    </div>
                    <div class="step-item" data-step="5">
                        <div class="step-indicator"><span class="step-badge">P2</span></div>
                        <div class="step-body"><span class="step-label">业务契合度</span></div>
                    </div>
                    <div class="step-item" data-step="6">
                        <div class="step-indicator"><span class="step-badge">P2</span></div>
                        <div class="step-body"><span class="step-label">竞争力差异化</span></div>
                    </div>
                    <div class="step-item" data-step="7">
                        <div class="step-indicator"><span class="step-icon-svg">📊</span></div>
                        <div class="step-body"><span class="step-label">生成诊断报告</span></div>
                    </div>
                </div>
            </div>
        `;
        
        document.body.appendChild(modal);
        
        // 添加样式
        const style = document.createElement('style');
        style.textContent = `
            @keyframes fadeIn { from { opacity: 0; } to { opacity: 1; } }
            @keyframes slideUp { from { opacity: 0; transform: translateY(12px); } to { opacity: 1; transform: translateY(0); } }
            @keyframes dotBounce { 0%,100% { transform: scale(0.55); opacity: 0.35; } 50% { transform: scale(1); opacity: 1; } }

            .diag-card {
                background: #fff; border-radius: 18px; padding: 22px 20px 16px;
                max-width: 340px; width: 90%;
                box-shadow: 0 4px 24px rgba(0,0,0,0.08), 0 0 0 1px rgba(0,0,0,0.04);
                animation: slideUp 0.35s ease;
            }
            .diag-header {
                text-align: center; margin-bottom: 14px;
            }
            .diag-header h2 {
                font-size: 0.95rem; font-weight: 600; color: #1E293B; margin: 8px 0 2px;
            }
            .diag-header p {
                font-size: 0.72rem; color: #94A3B8; margin: 0;
            }
            .diag-spinner {
                display: flex; gap: 5px; justify-content: center; padding: 4px 0;
            }
            .diag-dot-bounce {
                width: 6px; height: 6px; border-radius: 50%; background: #4A90E2;
                animation: dotBounce 1.2s ease-in-out infinite;
            }
            .diag-dot-bounce:nth-child(2) { animation-delay: 0.15s; }
            .diag-dot-bounce:nth-child(3) { animation-delay: 0.3s; }

            .diag-bar-wrap { margin-bottom: 12px; }
            .diag-bar-track {
                width: 100%; height: 3px; background: #F1F5F9; border-radius: 3px; overflow: hidden;
                margin-bottom: 6px;
            }
            .diag-bar-fill {
                width: 5%; height: 100%; background: linear-gradient(90deg, #4A90E2, #6366F1);
                border-radius: 3px; transition: width 0.6s ease;
            }
            .diag-bar-info {
                display: flex; align-items: center; gap: 5px;
                font-size: 0.68rem; color: #94A3B8;
            }
            .diag-bar-info span:first-child { font-weight: 600; color: #4A90E2; }
            .diag-sep { color: #CBD5E1; }

            .diag-steps { display: flex; flex-direction: column; gap: 2px; }

            .step-item {
                display: flex; align-items: center; gap: 9px;
                padding: 7px 10px; border-radius: 8px;
                transition: all 0.35s ease;
            }
            .step-item.active { background: #F5F9FF; }
            .step-item.completed { opacity: 0.45; }

            .step-indicator {
                width: 26px; height: 26px; border-radius: 8px;
                background: #F1F5F9; display: flex; align-items: center; justify-content: center;
                flex-shrink: 0; transition: all 0.35s ease;
            }
            .step-item.active .step-indicator {
                background: #4A90E2; color: #fff;
                box-shadow: 0 2px 8px rgba(74,144,226,0.25);
            }
            .step-item.completed .step-indicator {
                background: #ECFDF5; color: #10B981;
            }

            .step-badge {
                font-size: 0.58rem; font-weight: 700; letter-spacing: 0.3px;
                color: #94A3B8;
            }
            .step-item.active .step-badge { color: #fff; }
            .step-item.completed .step-badge { color: #10B981; }

            .step-icon-svg { font-size: 0.75rem; opacity: 0.5; }
            .step-item.active .step-icon-svg { opacity: 1; }
            .step-item.completed .step-icon-svg { filter: grayscale(1); }

            .step-body { flex: 1; }
            .step-label {
                font-size: 0.76rem; font-weight: 500; color: #94A3B8;
                transition: color 0.35s ease;
            }
            .step-item.active .step-label { color: #1E293B; }
            .step-item.completed .step-label { color: #94A3B8; }
        `;
        document.head.appendChild(style);
        
        return modal;
    }

    // 更新诊断进度
    function updateDiagnosisProgress(step, percentage, statusText) {
        const progressBar = document.getElementById('progressBar');
        const progressPercentage = document.getElementById('progressPercentage');
        const steps = document.querySelectorAll('.step-item');
        
        if (progressBar && progressPercentage) {
            progressBar.style.width = `${percentage}%`;
            progressPercentage.textContent = `${percentage}%`;
        }
        
        steps.forEach((stepItem, index) => {
            const stepNum = index + 1;
            if (stepNum < step) {
                stepItem.classList.add('completed');
                stepItem.classList.remove('active');
                const status = stepItem.querySelector('.step-status');
                if (status) status.textContent = '完成';
            } else if (stepNum === step) {
                stepItem.classList.add('active');
                stepItem.classList.remove('completed');
                const status = stepItem.querySelector('.step-status');
                if (status) status.textContent = statusText;
            } else {
                stepItem.classList.remove('active', 'completed');
                const status = stepItem.querySelector('.step-status');
                if (status) status.textContent = '准备中...';
            }
        });
    }

    // 开始倒计时
    function startCountdown(duration, callback) {
        let elapsed = 0;
        const el = document.getElementById('countdown');
        const step = 3;

        const tick = () => {
            elapsed += step;
            if (elapsed >= duration) {
                if (callback) callback();
                return;
            }
            if (el) el.textContent = `${elapsed}秒`;
            setTimeout(tick, step * 1000);
        };
        setTimeout(tick, step * 1000);

        return { clear: () => {} };
    }

    // 启动诊断流程
    async function startDiagnosisProcess(file, job) {
        let modal = null;
        let countdownInterval = null;
        
        try {
            // 创建诊断模态框
            modal = createDiagnosisModal();
            countdownInterval = startCountdown(80);
            
            // 诊断完成标志，用于防止进度回退
            let diagnosisCompleted = false;
            
            // 进度更新步骤函数（只在诊断流程中使用）
            async function updateProgressStep(step, startPercentage, endPercentage, statusText) {
                // 如果诊断已完成，跳过进度更新
                if (diagnosisCompleted) return;
                
                updateDiagnosisProgress(step, startPercentage, statusText);
                
                // 等待3秒，但每秒检查一次诊断是否完成
                for (let i = 0; i < 3; i++) {
                    if (diagnosisCompleted) return;
                    await new Promise(resolve => setTimeout(resolve, 1000));
                }
                
                // 再次检查诊断是否完成
                if (diagnosisCompleted) return;
                updateDiagnosisProgress(step, endPercentage, '完成');
            }
            
            // 启动进度更新（与诊断并行执行）
            async function startProgressUpdate() {
                await updateProgressStep(1, 5, 15, '简历解析');
                await updateProgressStep(2, 15, 28, '内容完整性');
                await updateProgressStep(3, 28, 42, '技能匹配度');
                await updateProgressStep(4, 42, 56, '经验说服力');
                await updateProgressStep(5, 56, 70, '业务契合度');
                await updateProgressStep(6, 70, 85, '竞争力差异化');
                if (diagnosisCompleted) return;
                updateDiagnosisProgress(6, 85, '分析完成');
            }

            // 开始诊断流程
            updateDiagnosisProgress(1, 5, '正在解析...');
            const resumeText = await uploadResume(file);
            console.log('清洗后的简历内容:', resumeText);
            
            // 并行执行：进度更新和实际诊断
            const progressUpdate = startProgressUpdate();
            const diagnosisResult = diagnoseResume(job, resumeText);
            
            // 等待诊断完成
            const result = await diagnosisResult;
            
            // 标记诊断已完成
            diagnosisCompleted = true;
            
            // 清理计时器
            countdownInterval = null;
            
            // 存储结果
            sessionStorage.setItem('diagnoseResult', JSON.stringify(result.diagnose_result));
            sessionStorage.setItem('diagnoseRemain', result.diagnose_remain);
            sessionStorage.setItem('resumeText', resumeText);
            sessionStorage.setItem('jobDescription', job);
            
            // 完成进度显示
            updateDiagnosisProgress(7, 100, '完成');
            
            // 等待进度更新完成（如果还没完成） - 但诊断已完成标志会阻止它更新进度
            await progressUpdate;
            
            // 短暂延迟让用户看到完成状态
            await new Promise(resolve => setTimeout(resolve, 1000));
            
            // 移除模态框并跳转
            if (modal) modal.remove();
            window.location.href = 'diagnose.html';
            
        } catch (error) {
            // 错误处理：清理资源
            if (countdownInterval) {
                countdownInterval = null;
            }
            if (modal) {
                modal.remove();
            }
            throw error; // 重新抛出错误，由上层处理
        }
    }

    // 状态变量
    let fileUploaded = false;
    let currentFile = null;

    // ── 本地测试模式 ──
    const isLocalhost = window.location.hostname === 'localhost' ||
                        window.location.hostname === '127.0.0.1';
    if (isLocalhost) {
        const testLoginArea = document.getElementById('testLoginArea');
        if (testLoginArea) testLoginArea.style.display = 'block';

        document.getElementById('testLoginBtn')?.addEventListener('click', async () => {
            const username = document.getElementById('testUsername').value.trim() || 'default';
            const btn = document.getElementById('testLoginBtn');
            btn.disabled = true;
            btn.querySelector('span').textContent = '登录中...';

            try {
                const result = await wechatLogin(`test_${username}`);
                // 获取会员信息并切换 UI
                const info = await getMemberInfo();
                document.getElementById('loginSection').style.display = 'none';
                document.getElementById('uploadSection').style.display = 'block';
                document.getElementById('memberBadge').style.display = 'flex';
                document.getElementById('memberBadgeText').textContent =
                    `${info.member_type === 'paid' ? '付费会员' : '免费会员'} · 剩余诊断${info.diagnose_remain}次`;
            } catch (err) {
                alert('本地测试登录失败: ' + err.message);
            } finally {
                btn.disabled = false;
                btn.querySelector('span').textContent = '本地测试登录';
            }
        });
    }

    // 绑定事件
    document.getElementById('wechatLoginBtn')?.addEventListener('click', () => {
        const appid = 'wx80d6e598376b5601';
        const redirectUri = encodeURIComponent(`${window.location.origin}/auth/callback/wechat`);
        const state = 'STATE';
        
        // 生成微信授权URL
        const authUrl = `https://open.weixin.qq.com/connect/qrconnect?appid=${appid}&redirect_uri=${redirectUri}&response_type=code&scope=snsapi_login&state=${state}#wechat_redirect`;
        
        console.log('微信授权URL:', authUrl);
        window.location.href = authUrl;
    });

    const jobDesc = document.getElementById('jobDesc');
    const uploadBtn = document.getElementById('uploadBtn');
    const uploadArea = document.getElementById('uploadArea');
    const resumeFile = document.getElementById('resumeFile');
    const clearAllBtn = document.getElementById('clearAllBtn');

    jobDesc.addEventListener('input', updateCharCount);
    uploadArea.addEventListener('click', () => resumeFile.click());
    uploadArea.addEventListener('dragover', handleDragOver);
    uploadArea.addEventListener('dragleave', handleDragLeave);
    uploadArea.addEventListener('drop', handleDrop);
    resumeFile.addEventListener('change', handleFileSelect);
    clearAllBtn.addEventListener('click', clearAll);
    document.getElementById('logoutBtn')?.addEventListener('click', logout);
    document.getElementById('downloadTemplateBtn')?.addEventListener('click', () => {
        const template = `个人简历

【基本信息】
姓名：
性别：
出生年月：
联系电话：
电子邮箱：
毕业院校：
专业：          学历：
毕业时间：

【求职意向】
期望职位：
期望城市：
期望薪资：

【教育背景】
20XX.09 - 20XX.06  XX大学  XX专业  本科/硕士
主修课程：

【实习经历】
20XX.XX - 20XX.XX  XX公司  XX岗位
-
-

【项目经历】
20XX.XX - 20XX.XX  XX项目
项目描述：
个人职责：
-
-

【技能证书】
-
-

【自我评价】
-
- `;
        const blob = new Blob([template], { type: 'text/plain;charset=utf-8' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = '简历模板.txt';
        a.click();
        URL.revokeObjectURL(url);
    });

    // 绑定生成按钮点击事件
    uploadBtn.addEventListener('click', async () => {
        const file = currentFile;
        const job = jobDesc.value.trim();
        
        if (!file || job.length < 20) {
            showError('请填写岗位描述（至少20字）并选择简历文件');
            return;
        }

        const originalHTML = uploadBtn.innerHTML;
        uploadBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> 正在准备诊断...';
        uploadBtn.disabled = true;

        try {
            const info = await getMemberInfo();
            console.log('会员信息响应:', info);
            // 健壮性检查：确保info存在且diagnose_remain是有效数字
            if (!info || typeof info.diagnose_remain === 'undefined' || info.diagnose_remain === null) {
                console.error('获取会员信息失败或diagnose_remain字段缺失:', info);
                showError('无法获取诊断次数信息，请重新登录');
                uploadBtn.innerHTML = originalHTML;
                uploadBtn.disabled = false;
                return;
            }
            
            // 转换为数字并检查
            const diagnoseRemain = Number(info.diagnose_remain);
            console.log('诊断次数检查:', { 
                raw: info.diagnose_remain, 
                converted: diagnoseRemain, 
                isNaN: isNaN(diagnoseRemain), 
                isLessOrEqualZero: diagnoseRemain <= 0 
            });
            if (isNaN(diagnoseRemain) || diagnoseRemain <= 0) {
                console.log('诊断次数不足或无效，跳转到支付页面，剩余次数:', diagnoseRemain);
                // 恢复按钮状态
                uploadBtn.innerHTML = originalHTML;
                uploadBtn.disabled = false;
                // 跳转到支付页面
                window.location.href = 'payment.html?from=diagnose';
                return;
            } else {
                // 诊断次数 > 0，执行诊断流程
                await startDiagnosisProcess(file, job);
            }
        } catch (e) {
            // 错误处理：显示错误信息并恢复按钮状态
            showError(e.message);
            uploadBtn.innerHTML = originalHTML;
            uploadBtn.disabled = false;
            updateGenerateButton();
        }
    });

    // 页面初始化
    (async () => {
        await handleWechatCallback();
        await checkLogin();
        // 渲染页脚信息
        renderPageFooter('index');
    })();
}

// 诊断页面初始化
function initDiagnosePage() {
    // 获取诊断结果和简历文本
    const diagnoseResultStr = sessionStorage.getItem('diagnoseResult');
    const resumeText = sessionStorage.getItem('resumeText');
    
    console.log('diagnoseResultStr:', diagnoseResultStr ? '存在' : '不存在');
    console.log('resumeText:', resumeText ? `存在，长度: ${resumeText.length}` : '不存在');
    
    if (!diagnoseResultStr || !resumeText) {
        console.error('诊断结果或简历文本不存在，跳转到首页');
        showError('简历数据已过期，请返回首页重新上传简历');
        setTimeout(() => {
            window.location.href = 'index.html';
        }, 2000);
        return;
    }

    let diagnoseResult;
    try {
        diagnoseResult = JSON.parse(diagnoseResultStr);
    } catch (e) {
        console.error('解析诊断结果失败:', e);
        showError('诊断结果数据损坏，请重新上传简历');
        setTimeout(() => {
            window.location.href = 'index.html';
        }, 2000);
        return;
    }

    // 渲染诊断结果
    function renderDiagnoseResult() {
        try {
            const passList = document.getElementById('passList');
            const improveList = document.getElementById('improveList');
            const suggestionList = document.getElementById('suggestionList');

            if (!passList || !improveList || !suggestionList) {
                console.error('找不到诊断结果列表元素');
                return;
            }

            passList.innerHTML = '';
            improveList.innerHTML = '';
            suggestionList.innerHTML = '';

            // ── 关键词匹配分析 ──
            const keywordCard = document.getElementById('keywordCard');
            const matchingKwEl = document.getElementById('matchingKeywords');
            const missingKwEl = document.getElementById('missingKeywords');
            const hasMatching = diagnoseResult.matching_keywords && diagnoseResult.matching_keywords.length > 0;
            const hasMissing = diagnoseResult.missing_keywords && diagnoseResult.missing_keywords.length > 0;

            if (keywordCard && (hasMatching || hasMissing)) {
                keywordCard.style.display = '';
                if (matchingKwEl) {
                    matchingKwEl.innerHTML = hasMatching
                        ? diagnoseResult.matching_keywords.map(k => `<span class="keyword-tag match">${k}</span>`).join('')
                        : '<span class="keyword-tag none">暂无匹配关键词</span>';
                }
                if (missingKwEl) {
                    missingKwEl.innerHTML = hasMissing
                        ? diagnoseResult.missing_keywords.map(k => `<span class="keyword-tag miss">${k}</span>`).join('')
                        : '<span class="keyword-tag none">无缺失关键词</span>';
                }
            } else if (keywordCard) {
                keywordCard.style.display = 'none';
            }

            // ── 总体评级 ──
            const overallEl = document.getElementById('overallRating');
            if (overallEl && diagnoseResult.overall) {
                overallEl.textContent = diagnoseResult.overall;
                overallEl.className = 'score-badge';
                if (diagnoseResult.overall.includes('优秀')) {
                    overallEl.classList.add('score-excellent');
                } else if (diagnoseResult.overall.includes('合格')) {
                    overallEl.classList.add('score-good');
                } else {
                    overallEl.classList.add('score-need-improve');
                }
            }

            // ── 维度渲染 ──
            if (diagnoseResult && diagnoseResult.dimensions && Array.isArray(diagnoseResult.dimensions)) {
                let passCount = 0;
                let improveCount = 0;

                diagnoseResult.dimensions.forEach(d => {
                    if (!d || !d.name) return;

                    const li = document.createElement('li');
                    li.className = 'result-item';

                    const priorityBadge = d.priority
                        ? `<span class="priority-badge priority-${d.priority.toLowerCase()}">${d.priority}</span>`
                        : '';

                    const issueQuote = d.issue_quote
                        ? `<div class="issue-quote">${d.issue_quote}</div>`
                        : '';

                    if (d.level === '优秀') {
                        li.classList.add('success');
                        li.innerHTML = `
                            <div class="result-item-icon">
                                <i class="fas fa-check"></i>
                            </div>
                            <div class="result-item-content">
                                <div class="result-item-title">${d.name}：${d.level || '优秀'}${priorityBadge}</div>
                                ${issueQuote}
                                <div class="result-item-desc">${d.suggestion || '表现良好'}</div>
                            </div>
                        `;
                        passList.appendChild(li);
                        passCount++;
                    } else {
                        li.classList.add(d.priority === 'P0' ? 'error' : 'warning');
                        li.innerHTML = `
                            <div class="result-item-icon">
                                <i class="fas fa-${d.priority === 'P0' ? 'times' : 'exclamation-triangle'}"></i>
                            </div>
                            <div class="result-item-content">
                                <div class="result-item-title">${d.name}：${d.level || '需改进'}${priorityBadge}</div>
                                ${issueQuote}
                                <div class="result-item-desc">${d.suggestion || '建议优化'}</div>
                            </div>
                        `;
                        improveList.appendChild(li);
                        improveCount++;
                    }
                });

                const passCountEl = document.getElementById('passCount');
                const improveCountEl = document.getElementById('improveCount');
                if (passCountEl) passCountEl.textContent = `${passCount}项通过`;
                if (improveCountEl) improveCountEl.textContent = `${improveCount}项待提升`;

                // ── 优化建议总结 ──
                if (diagnoseResult.summary) {
                    const li = document.createElement('li');
                    li.className = 'result-item';
                    li.style.borderLeftColor = '#6C5CE7';
                    li.innerHTML = `
                        <div class="result-item-icon" style="color: #6C5CE7;">
                            <i class="fas fa-lightbulb"></i>
                        </div>
                        <div class="result-item-content">
                            <div class="result-item-title">综合建议</div>
                            <div class="result-item-desc">${diagnoseResult.summary}</div>
                        </div>
                    `;
                    suggestionList.appendChild(li);
                }
            }

            const overallDescEl = document.getElementById('overallDesc');
            if (overallDescEl && diagnoseResult && diagnoseResult.summary) {
                overallDescEl.textContent = diagnoseResult.summary;
            }
        } catch (e) {
            console.error('renderDiagnoseResult 内部错误:', e);
            throw e;
        }
    }

    // 显示剩余次数
    (async () => {
        try {
            console.log('正在获取会员信息...');
            const info = await getMemberInfo();
            console.log('获取会员信息成功:', info);
            
            // 更新页面显示
            document.getElementById('diagnoseRemain').textContent = info.diagnose_remain;
            document.getElementById('optimizeRemain').textContent = info.optimize_remain;
            if (info.optimize_remain > 0) {
                document.getElementById('optimizeBtnText').textContent = `一键优化简历 (剩余次数: ${info.optimize_remain})`;
            } else {
                document.getElementById('optimizeBtnText').textContent = '次数不足，升级会员';
            }
            
            // 同时更新 sessionStorage 中的数据
            sessionStorage.setItem('diagnoseRemain', info.diagnose_remain);
            sessionStorage.setItem('optimizeRemain', info.optimize_remain);
        } catch (e) {
            console.error('获取会员信息失败:', e);
            showError('获取会员信息失败，请重新登录');
            // 清除token并跳转到登录页面
            clearToken();
            setTimeout(() => {
                window.location.href = 'index.html';
            }, 2000);
        }
    })();

    // 渲染诊断结果
    try {
        renderDiagnoseResult();
    } catch (e) {
        console.error('渲染诊断结果失败:', e);
        showError('渲染诊断结果失败，请刷新页面重试');
    }

    // 绑定事件
    document.getElementById('optimizeBtn').addEventListener('click', async (e) => {
        e.preventDefault();
        e.stopPropagation();
        console.log('点击一键优化简历按钮');
        const optimizeBtn = document.getElementById('optimizeBtn');
        const originalText = optimizeBtn.innerHTML;
        
        optimizeBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> <span>正在准备优化...</span>';
        optimizeBtn.disabled = true;
        
        try {
            console.log('获取会员信息...');
            const info = await getMemberInfo();
            console.log('会员信息:', info);
            
            if (info.optimize_remain > 0) {
                const resumeText = sessionStorage.getItem('resumeText');
                console.log('简历文本长度:', resumeText ? resumeText.length : 0);
                
                if (!resumeText) {
                    // 简历文本不存在，提示用户返回首页重新上传
                    showError('简历数据已过期，请返回首页重新上传简历');
                    setTimeout(() => {
                        window.location.href = 'index.html';
                    }, 2000);
                    return;
                }
                
                // 保存需要优化的信息并跳转到优化页面
                sessionStorage.setItem('resumeText', resumeText);
                sessionStorage.setItem('optimizeVersion', 'A');
                sessionStorage.setItem('isStreaming', 'true');
                
                console.log('准备跳转到 optimization.html');
                // 直接跳转到优化页面
                window.location.href = 'optimization.html';
            } else {
                console.log('优化次数不足，跳转到 payment.html');
                // 存储当前页面来源，以便支付成功后跳转回来
                sessionStorage.setItem('fromPage', 'diagnose');
                window.location.href = 'payment.html';
            }
        } catch (e) {
            console.error('一键优化失败:', e);
            if (e.message.includes('次数不足')) {
                showError('您的免费优化次数已用完，请购买套餐继续使用');
                setTimeout(() => {
                    window.location.href = 'payment.html';
                }, 3000);
            } else if (e.message.includes('400')) {
                showError('操作失败，请检查您的操作');
            } else {
                showError('优化失败: ' + e.message);
            }
            optimizeBtn.innerHTML = originalText;
            optimizeBtn.disabled = false;
        }
    });

    document.getElementById('backHomeBtn').addEventListener('click', () => {
        window.location.href = 'index.html';
    });

    // 渲染页脚信息
    renderPageFooter('diagnose');
}

// 优化页面初始化

    // ── 提取修复清单（P0/P1）──
    function extractFixList(diagnoseResult) {
        if (!diagnoseResult || !diagnoseResult.dimensions) return [];
        return diagnoseResult.dimensions
            .filter(d => d.priority === 'P0' || d.priority === 'P1')
            .map(d => ({
                dimension: d.name || '',
                priority: d.priority || '',
                issue: d.issue_quote || '',
                direction: d.suggestion || ''
            }));
    }

function initOptimizationPage() {
    // 检查登录状态
    if (!getToken()) {
        window.location.href = 'index.html';
        return;
    }

    // 检查是否有优化数据（流式模式下优化文本尚未保存，需放行）
    const storedOptimizedText = sessionStorage.getItem('optimizedText');
    const isStreaming = sessionStorage.getItem('isStreaming') === 'true';
    if (!storedOptimizedText && !isStreaming) {
        window.location.href = 'diagnose.html';
        return;
    }

    // 验证登录状态有效性
    (async () => {
        try {
            await getMemberInfo();
        } catch (e) {
            showError('登录已过期，请重新登录');
            clearToken();
            setTimeout(() => {
                window.location.href = 'index.html';
            }, 2000);
        }
    })();

    let optimizedResumeText = '';
    let renderTimer = null;
    let lastRenderText = '';

    const optimizedContent = document.getElementById('optimizedContent');
    const downloadBtn = document.getElementById('downloadBtn');
    const copyBtn = document.getElementById('copyBtn');

    function formatResumeText(text, isComplete = false) {
        if (!text) return '';
        
        // 检查是否是 JSON 字符串
        try {
            const jsonData = JSON.parse(text);
            // 如果是 JSON 对象，格式化为 HTML
            let formattedText = '';
            
            Object.keys(jsonData).forEach(key => {
                const value = jsonData[key];
                formattedText += `<h3 class="resume-section-title">${key}</h3>`;
                
                if (typeof value === 'object' && value !== null) {
                    if (Array.isArray(value)) {
                        // 数组处理
                        value.forEach(item => {
                            if (typeof item === 'object' && item !== null) {
                                Object.keys(item).forEach(itemKey => {
                                    formattedText += `<div class="resume-item"><strong>${itemKey}：</strong>${item[itemKey]}</div>`;
                                });
                            } else {
                                formattedText += `<div class="resume-item">${item}</div>`;
                            }
                        });
                    } else {
                        // 对象处理
                        Object.keys(value).forEach(itemKey => {
                            const itemValue = value[itemKey];
                            if (Array.isArray(itemValue)) {
                                formattedText += `<div class="resume-item"><strong>${itemKey}：</strong>${itemValue.join('、')}</div>`;
                            } else {
                                formattedText += `<div class="resume-item"><strong>${itemKey}：</strong>${itemValue}</div>`;
                            }
                        });
                    }
                } else {
                    // 普通值处理
                    formattedText += `<p class="resume-text">${value}</p>`;
                }
                
                formattedText += '<div class="resume-section"></div>';
            });
            
            return formattedText;
        } catch (e) {
            // 如果不是 JSON 字符串，按普通文本处理
            const lines = text.split('\n');
            let formattedText = '';
            
            lines.forEach(line => {
                line = line.trim();
                if (!line) {
                    formattedText += '<div class="resume-section"></div>';
                } else if (line.endsWith('：') || line.endsWith(':')) {
                    formattedText += `<h3 class="resume-section-title">${line.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')}</h3>`;
                } else if (line.startsWith('- ') || line.startsWith('• ')) {
                    formattedText += `<div class="resume-item">${line.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')}</div>`;
                } else {
                    formattedText += `<p class="resume-text">${line.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')}</p>`;
                }
            });
            
            // 添加打字光标效果
            if (!isComplete && formattedText) {
                formattedText += '<span class="typing-cursor"></span>';
            }
            
            return formattedText;
        }
    }

    async function optimizeWithRetry(resumeText, version, maxRetries = 3) {
        let lastError = null;
        
        for (let i = 0; i < maxRetries; i++) {
            try {
                console.log(`第 ${i + 1} 次尝试优化简历...`);
                
                const jobDescription = sessionStorage.getItem('jobDescription') || '';
                const diagnoseResult = (() => {
                    try {
                        const raw = sessionStorage.getItem('diagnoseResult');
                        return raw ? JSON.parse(raw) : null;
                    } catch (_) { return null; }
                })();
                const fixList = extractFixList(diagnoseResult);
                console.log('优化参数: hasJD=' + !!jobDescription + ', fixCount=' + fixList.length);

                await optimizeResumeStream(
                    resumeText, 
                    version,
                    jobDescription,
                    fixList,
                    (data) => {
                        // 处理流式数据
                        console.log('接收到流式数据:', data);
                        // 尝试多种可能的数据字段
                        let textChunk = data.optimized_text || data.content || data.text || data.chunk;
                        if (textChunk) {
                            optimizedResumeText += textChunk;
                            console.log('已接收文本长度:', optimizedResumeText.length, '当前块长度:', textChunk.length);
                            
                            // 使用防抖渲染减少不必要的重绘
                            if (renderTimer) clearTimeout(renderTimer);
                            renderTimer = setTimeout(() => {
                                // 只在内容真正变化时才重新渲染
                                if (lastRenderText !== optimizedResumeText) {
                                    optimizedContent.innerHTML = formatResumeText(optimizedResumeText);
                                    lastRenderText = optimizedResumeText;
                                    // 自动滚动到底部
                                    optimizedContent.scrollTop = optimizedContent.scrollHeight;
                                }
                            }, 16);
                        } else {
                            console.warn('数据中没有文本字段:', data);
                        }
                    },
                        
                    (optimizeRemain) => {
                        // 优化完成
                        console.log('优化完成，剩余次数:', optimizeRemain);
                        // 保存结果
                        sessionStorage.setItem('optimizedText', optimizedResumeText);
                        sessionStorage.setItem('optimizeRemain', optimizeRemain);
                        
                        // 显示完成信息（移除光标）
                        if (renderTimer) clearTimeout(renderTimer);
                        optimizedContent.innerHTML = formatResumeText(optimizedResumeText, true);
                        lastRenderText = optimizedResumeText;
                        optimizedContent.scrollTop = optimizedContent.scrollHeight;
                    },
                    (error) => {
                        // 错误处理
                        console.error('优化失败:', error);
                        showError('优化失败: ' + error.message);
                        if (renderTimer) clearTimeout(renderTimer);
                        setTimeout(() => {
                            window.location.href = 'diagnose.html';
                        }, 2000);
                    }
                );
                
                return; // 成功则退出
            } catch (error) {
                lastError = error;
                console.warn(`第 ${i + 1} 次尝试失败:`, error);
                
                if (i < maxRetries - 1) {
                    // 等待后重试
                    const waitTime = 2000 * (i + 1);
                    console.log(`等待 ${waitTime}ms 后重试...`);
                    await new Promise(resolve => setTimeout(resolve, waitTime));
                    showError(`正在重试... (${i + 1}/${maxRetries})`);
                }
            }
        }
        
        throw lastError;
    }

    async function loadDataFromStorage() {
        let storedOptimizedText = sessionStorage.getItem('optimizedText');
        const isStreaming = sessionStorage.getItem('isStreaming') === 'true';
        const resumeText = sessionStorage.getItem('resumeText');
        const version = sessionStorage.getItem('optimizeVersion') || 'A';
        const jobDescription = sessionStorage.getItem('jobDescription') || '';
        const diagnoseResult = (() => {
            try {
                const raw = sessionStorage.getItem('diagnoseResult');
                return raw ? JSON.parse(raw) : null;
            } catch (_) { return null; }
        })();
        const fixList = extractFixList(diagnoseResult);

        if (isStreaming && resumeText) {
            // 清除 streaming 标记
            sessionStorage.removeItem('isStreaming');
            
            // 显示加载状态
            optimizedContent.innerHTML = `
                <div style="text-align: center; padding: 20px;">
                    <div style="width: 40px; height: 40px; border: 3px solid #4A90E2; border-top: 3px solid transparent; border-radius: 50%; margin: 0 auto 15px; animation: spin 1s linear infinite;"></div>
                    <p style="color: var(--gray-500);">AI 正在生成优化内容，请稍候...</p>
                </div>
            `;
            
            // 重置优化文本
            optimizedResumeText = '';
            
            // 调用流式优化（带重试机制）
            try {
                await optimizeWithRetry(resumeText, version, 3);
            } catch (e) {
                console.error('流式优化失败:', e);
                showError('优化失败: ' + e.message);
                if (renderTimer) clearTimeout(renderTimer);
                setTimeout(() => {
                    window.location.href = 'diagnose.html';
                }, 2000);
            }
        } else if (!storedOptimizedText) {
            // 没有优化数据，显示提示信息
            optimizedContent.innerHTML = `
                <div style="text-align: center; padding: 40px;">
                    <i class="fas fa-info-circle" style="font-size: 48px; color: var(--gray-400); margin-bottom: 20px;"></i>
                    <p style="color: var(--gray-500); font-size: 16px; margin-bottom: 20px;">未找到优化结果</p>
                    <p style="color: var(--gray-400); font-size: 14px;">请先上传简历并进行诊断，然后点击"一键优化简历"按钮</p>
                    <a href="diagnose.html" style="display: inline-block; margin-top: 20px; padding: 12px 24px; background: var(--primary); color: white; text-decoration: none; border-radius: 8px; font-weight: 500;">
                        前往诊断页面
                    </a>
                </div>
            `;
            return;
        } else {
            optimizedResumeText = storedOptimizedText;
            optimizedContent.innerHTML = formatResumeText(optimizedResumeText);
        }
    }

    function handleDownload(e) {
        e.preventDefault();
        const originalHTML = downloadBtn.innerHTML;
        downloadBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i><span>生成文件中...</span>';

        setTimeout(() => {
            // 生成 Word 兼容 HTML 文档
            const wordHtml = `<!DOCTYPE html>
<html xmlns:o="urn:schemas-microsoft-com:office:office" xmlns:w="urn:schemas-microsoft-com:office:word">
<head><meta charset="utf-8"><title>优化简历</title></head>
<body>${optimizedResumeText.replace(/\n/g, '<br>').replace(/\*\*(.+?)\*\*/g, '<b>$1</b>')}</body>
</html>`;
            const blob = new Blob([wordHtml], { type: 'application/msword;charset=utf-8' });
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = '优化后的简历.doc';
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            URL.revokeObjectURL(url);
            downloadBtn.innerHTML = originalHTML;
        }, 500);
    }

    function handleCopy(e) {
        e.preventDefault();
        navigator.clipboard.writeText(optimizedResumeText)
            .then(() => {
                const originalHTML = copyBtn.innerHTML;
                copyBtn.innerHTML = '<i class="fas fa-check"></i><span>已复制到剪贴板</span>';
                setTimeout(() => copyBtn.innerHTML = originalHTML, 2000);
            })
            .catch(err => {
                console.error('复制失败:', err);
                alert('复制失败，请手动选择文本复制。');
            });
    }

    // 渲染页脚信息
    renderPageFooter('optimization');

    // 绑定事件
    document.getElementById('backHomeBtn')?.addEventListener('click', () => {
        window.location.href = 'index.html';
    });

    downloadBtn.addEventListener('click', handleDownload);
    copyBtn.addEventListener('click', handleCopy);

    // 初始化
    loadDataFromStorage();
}

// 支付页面初始化
function initPaymentPage() {
    // 检查登录状态
    if (!getToken()) {
        window.location.href = 'index.html';
        return;
    }

    // 验证登录状态有效性
    (async () => {
        try {
            await getMemberInfo();
        } catch (e) {
            showError('登录已过期，请重新登录');
            clearToken();
            setTimeout(() => {
                window.location.href = 'index.html';
            }, 2000);
        }
    })();

    let selectedPlan = 'premium';
    let selectedPaymentMethod = 'wechat';
    let currentOrder = null;

    const planSelectButtons = document.querySelectorAll('.plan-select');
    const paymentMethods = document.querySelectorAll('.payment-method');
    const payButton = document.getElementById('payButton');
    const selectedPlanName = document.getElementById('selectedPlanName');
    const selectedPlanPrice = document.getElementById('selectedPlanPrice');
    const selectedPlanCount = document.getElementById('selectedPlanCount');
    const selectedPlanTotal = document.getElementById('selectedPlanTotal');

    const plans = {
        basic: {
            name: '基础套餐',
            price: 10,
            count: 1,
            total: 10,
            description: '¥10/次'
        },
        premium: {
            name: '高级套餐',
            price: 20,
            count: 4,
            total: 20,
            description: '¥20/4次'
        }
    };

    function updateSelectedPlanInfo() {
        const plan = plans[selectedPlan];
        selectedPlanName.textContent = plan.name;
        selectedPlanPrice.textContent = `¥${plan.price}`;
        selectedPlanCount.textContent = `${plan.count}次`;
        selectedPlanTotal.textContent = `¥${plan.total}`;
    }

    function updatePayButton() {
        const plan = plans[selectedPlan];
        payButton.disabled = false;
        payButton.innerHTML = `
            <i class="fas fa-lock"></i>
            <span>安全支付 ¥${plan.total}</span>
        `;
    }

    function showQRCodeModal(qrCodeUrl, outTradeNo, initialOptimizeRemain, initialDiagnoseRemain) {
        const modal = document.createElement('div');
        modal.id = 'qrModal';
        modal.style.cssText = `
            position: fixed;
            top: 0;
            left: 0;
            right: 0;
            bottom: 0;
            background: rgba(0,0,0,0.5);
            display: flex;
            align-items: center;
            justify-content: center;
            z-index: 1000;
        `;
        modal.innerHTML = `
            <div style="background: white; padding: 40px; border-radius: 20px; text-align: center; max-width: 400px;">
                <h3 style="margin-bottom: 20px; color: #1E293B;">请使用微信扫码支付</h3>
                <img src="https://api.qrserver.com/v1/create-qr-code/?size=256x256&data=${encodeURIComponent(qrCodeUrl)}" alt="支付二维码" style="width: 256px; height: 256px; margin: 20px auto;">
                <p style="color: #64748B; margin-top: 20px;">
                    <i class="fas fa-spinner fa-spin"></i> 请扫码支付，支付成功后页面将自动跳转
                </p>
                <div style="display: flex; gap: 10px; justify-content: center; margin-top: 20px;">
                    <button id="cancelPayment" style="padding: 10px 30px; background: #94A3B8; color: white; border: none; border-radius: 8px; cursor: pointer;">
                        取消支付
                    </button>
                </div>
            </div>
        `;
        document.body.appendChild(modal);

        document.getElementById('cancelPayment').addEventListener('click', () => {
            closeQRCodeModal();
        });

        // 连接支付成功事件推送
        const sseCloser = connectPaymentSSE(outTradeNo, () => {
            closeQRCodeModal();
            showSuccessModal();
        });
        
        // 存储关闭函数到模态框元素上
        modal._sseCloser = sseCloser;
    }

    function connectPaymentSSE(outTradeNo, onPaid) {
        const token = getToken();
        if (!token) {
            console.error('未找到访问令牌');
            return null;
        }
        
        const url = `${baseUrl}/pay/events/${outTradeNo}`;
        const headers = {
            'Authorization': `Bearer ${token}`,
            'Accept': 'text/event-stream'
        };
        
        let sseConnection = null;
        let isClosed = false;
        
        const connect = () => {
            if (isClosed) return;
            
            fetch(url, { headers })
                .then(response => {
                    if (!response.ok) {
                        throw new Error(`SSE连接失败: ${response.status}`);
                    }
                    
                    const reader = response.body.getReader();
                    const decoder = new TextDecoder();
                    
                    const processStream = () => {
                        reader.read().then(({ done, value }) => {
                            if (done) {
                                if (!isClosed) {
                                    setTimeout(connect, 5000);
                                }
                                return;
                            }
                            
                            const chunk = decoder.decode(value);
                            const lines = chunk.split('\n');
                            for (const line of lines) {
                                if (line.startsWith('data: ')) {
                                    try {
                                        const data = JSON.parse(line.substring(6));
                                        if (data.event === 'paid') {
                                            if (onPaid) onPaid();
                                            closeSSE();
                                            return;
                                        }
                                    } catch (e) {
                                        console.warn('解析SSE数据失败:', e);
                                    }
                                }
                            }
                            
                            processStream();
                        }).catch(error => {
                            console.error('读取SSE流失败:', error);
                            if (!isClosed) {
                                setTimeout(connect, 5000);
                            }
                        });
                    };
                    
                    processStream();
                    
                    sseConnection = {
                        close: () => {
                            isClosed = true;
                            reader.cancel();
                        }
                    };
                })
                .catch(error => {
                    console.error('SSE连接错误:', error);
                    if (!isClosed) {
                        setTimeout(connect, 5000);
                    }
                });
        };
        
        const closeSSE = () => {
            if (sseConnection) {
                sseConnection.close();
                sseConnection = null;
            }
            isClosed = true;
        };
        
        connect();
        
        return closeSSE;
    }

    function closeQRCodeModal() {
        const modal = document.getElementById('qrModal');
        if (modal) {
            // 关闭 SSE 连接
            if (modal._sseCloser) {
                modal._sseCloser();
            }
            modal.remove();
        }
        updatePayButton();
    }



    function showSuccessModal() {
        const modal = document.createElement('div');
        modal.style.cssText = `
            position: fixed;
            top: 0;
            left: 0;
            right: 0;
            bottom: 0;
            background: rgba(0,0,0,0.5);
            display: flex;
            align-items: center;
            justify-content: center;
            z-index: 1000;
        `;
        modal.innerHTML = `
            <div style="background: white; padding: 40px; border-radius: 20px; text-align: center; max-width: 400px;">
                <div style="width: 80px; height: 80px; background: #10B981; border-radius: 50%; display: flex; align-items: center; justify-content: center; margin: 0 auto 20px;">
                    <i class="fas fa-check" style="color: white; font-size: 40px;"></i>
                </div>
                <h3 style="margin-bottom: 16px; color: #1E293B;">支付成功！</h3>
                <p style="color: #64748B; margin-bottom: 30px;">正在跳转...</p>
                <div style="width: 100%; height: 4px; background: #E2E8F0; border-radius: 2px; overflow: hidden;">
                    <div id="progressBar" style="width: 0%; height: 100%; background: #10B981; transition: width 3s ease;"></div>
                </div>
            </div>
        `;
        document.body.appendChild(modal);

        setTimeout(() => {
            document.getElementById('progressBar').style.width = '100%';
        }, 100);

        const from = getQueryParam('from');
        const resumeText = sessionStorage.getItem('resumeText');
        
        // 无论是否有简历文本，都先跳转到支付成功页面
        // 在payok.html中根据情况决定是否跳转到diagnose.html
        let redirectUrl = 'payok.html';
        if (from) {
            redirectUrl += `?from=${from}`;
        }
        
        setTimeout(() => {
            window.location.href = redirectUrl;
        }, 5000); // 增加延迟时间至5秒，确保支付回调完成并清除缓存
    }

    async function handlePayment() {
        if (payButton.disabled) return;

        const originalHTML = payButton.innerHTML;
        payButton.innerHTML = `
            <i class="fas fa-spinner fa-spin"></i>
            <span>创建订单中...</span>
        `;
        payButton.disabled = true;

        try {
            const info = await getMemberInfo();
            
            // 验证会员信息数据
            if (typeof info.optimize_remain !== 'number' || typeof info.diagnose_remain !== 'number') {
                console.error('获取会员信息失败：数据格式不正确', info);
                showError('获取会员信息失败，请刷新页面重试');
                payButton.innerHTML = originalHTML;
                payButton.disabled = false;
                return;
            }
            
            const initialOptimizeRemain = info.optimize_remain;
            const initialDiagnoseRemain = info.diagnose_remain;
            
            console.log('开始支付流程，初始剩余次数:', { initialOptimizeRemain, initialDiagnoseRemain });
            
            const planId = selectedPlan === 'basic' ? 1 : 2;
            const order = await createOrder(planId);
            console.log('订单创建成功:', { 
                order_no: order.out_trade_no, 
                amount: order.amount, 
                plan: order.plan,
                qr_code_url: order.qr_code_url ? '已生成' : '无'
            });
            
            currentOrder = order;
            showQRCodeModal(order.qr_code_url, order.out_trade_no, initialOptimizeRemain, initialDiagnoseRemain);
            console.log('订单创建成功，请扫码支付');

        } catch (e) {
            showError('创建订单失败: ' + e.message);
            payButton.innerHTML = originalHTML;
            payButton.disabled = false;
        }
    }

    function handlePlanSelect(e) {
        const plan = e.currentTarget.dataset.plan;
        selectedPlan = plan;
        
        document.querySelectorAll('.plan-card').forEach(card => {
            card.classList.remove('selected', 'popular');
        });
        
        planSelectButtons.forEach(button => {
            button.classList.remove('selected', 'popular');
        });
        
        const planCard = e.currentTarget.closest('.plan-card');
        if (planCard) {
            planCard.classList.add('selected', 'popular');
        }
        
        e.currentTarget.classList.add('selected', 'popular');
        
        updateSelectedPlanInfo();
        updatePayButton();
    }

    function handlePaymentMethodSelect(e) {
        if (e.currentTarget.dataset.method !== 'wechat') {
            return;
        }
        const method = e.currentTarget.dataset.method;
        selectedPaymentMethod = method;
        paymentMethods.forEach(m => m.classList.remove('selected'));
        e.currentTarget.classList.add('selected');
    }

    // MVP only supports WeChat Pay

    // 绑定事件
    document.querySelectorAll('.plan-card').forEach(card => {
        card.addEventListener('click', function(e) {
            if (e.target.tagName === 'BUTTON') return;
            const button = card.querySelector('.plan-select');
            if (button) {
                button.click();
            }
        });
    });
    
    planSelectButtons.forEach(button => button.addEventListener('click', handlePlanSelect));
    paymentMethods.forEach(method => method.addEventListener('click', handlePaymentMethodSelect));
    payButton.addEventListener('click', handlePayment);
    
    // 设置默认选中的套餐
    const defaultPlanButton = document.querySelector(`.plan-select[data-plan="${selectedPlan}"]`);
    if (defaultPlanButton) {
        const planCard = defaultPlanButton.closest('.plan-card');
        if (planCard) {
            document.querySelectorAll('.plan-card').forEach(card => {
                card.classList.remove('popular');
            });
            planSelectButtons.forEach(button => {
                button.classList.remove('popular');
            });
            planCard.classList.add('selected', 'popular');
            defaultPlanButton.classList.add('selected', 'popular');
        }
    }
    
    updateSelectedPlanInfo();
    updatePayButton();

    // 渲染页脚信息
    renderPageFooter('payment');
}

// 渲染页面页脚
function renderPageFooter(pageType) {
    const container = document.querySelector('.container');
    if (container) {
        // 渲染新的页脚信息
        const footerInfo = renderFooterInfo(pageType);
        if (footerInfo) {
            // 使用 footerContainer 容器
            const footerContainer = document.getElementById('footerContainer');
            if (footerContainer) {
                footerContainer.innerHTML = '';
                footerContainer.appendChild(footerInfo);
            } else {
                // 后备方案：直接添加到容器末尾
                container.appendChild(footerInfo);
            }
        }
    }
}

// 页面加载完成后初始化
document.addEventListener('DOMContentLoaded', init);