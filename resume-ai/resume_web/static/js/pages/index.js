import { KEYS, renderPageFooter } from '../shared.js';
import { getToken, setToken, clearToken, wechatLogin, exchangeAuthCode, getMemberInfo, uploadResume, diagnoseResume } from '../api.js';
import { showError, showSuccess, showConfirm, getQueryParam } from '../components.js';

function initIndexPage() {
    console.log('[JWT-DEBUG] initIndexPage() 页面初始化开始', {
        currentPath: window.location.pathname,
        fullURL: window.location.href,
        sessionStorageKeys: Object.keys(sessionStorage),
        hasAccessToken: !!sessionStorage.getItem(KEYS.TOKEN)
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
                document.getElementById('previewSection').style.display = 'none';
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
        document.getElementById('previewSection').style.display = 'block';
        document.getElementById('uploadSection').style.display = 'none';
        document.getElementById('memberBadge').style.display = 'none';
    }

    // 处理微信登录回调（支持多种认证参数）
    async function handleWechatCallback() {
        console.log('[JWT-DEBUG] handleWechatCallback() 开始执行');
        const code = getQueryParam('code');          // 微信授权码
        const authCode = getQueryParam('auth_code'); // 一次性安全认证code
        
        console.log('[JWT-DEBUG] handleWechatCallback() URL参数检查:', {
            hasCode: !!code,
            hasAuthCode: !!authCode,
            currentURL: window.location.href
        });

        // 使用auth_code参数进行token交换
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

        // 使用微信授权码登录
        if (code) {
            try {
                console.log('[JWT-DEBUG] handleWechatCallback() 使用code参数进行微信登录');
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
            sessionStorage.setItem(KEYS.DIAGNOSE_RESULT, JSON.stringify(result.diagnose_result));
            sessionStorage.setItem(KEYS.DIAGNOSE_REMAIN, result.diagnose_remain);
            sessionStorage.setItem(KEYS.RESUME_TEXT, resumeText);
            sessionStorage.setItem(KEYS.JOB_DESCRIPTION, job);
            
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


document.addEventListener('DOMContentLoaded', initIndexPage);
