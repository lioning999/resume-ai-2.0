/**
 * 通用组件库
 */

// 渲染页脚信息 - 根据页面类型返回不同的页脚内容
function renderFooterInfo(pageType = 'default') {
    const footerInfo = document.createElement('div');
    footerInfo.className = 'footer-info';
    
    let content = '';
    
    switch (pageType) {
        case 'diagnose':
            content = `
                <div class="privacy-note">
                    <i class="fas fa-lock"></i>
                    <span>隐私保护: 您的简历文件已处理完成并从服务器删除</span>
                </div>
            `;
            break;
        case 'index':
            content = `
                <div class="privacy-note">
                    <i class="fas fa-lock"></i>
                    <span>安全提示：上传的文件仅用于AI分析，不会存储或用于其他目的,分析完成后立即删除</span>
                </div>
            `;
            break;
        case 'optimization':
            content = `
                <div class="privacy-note">
                    <i class="fas fa-lock"></i>
                    <span>隐私提示：您的简历内容仅用于本次优化分析，完成后会自动清除</span>
                </div>
            `;
            break;
        case 'payment':
            content = `
                <p>我们重视您的隐私，所有支付信息均通过加密通道传输，确保安全</p>
                <div class="privacy-note">
                    <i class="fas fa-lock"></i>
                    <span>安全提示：支付过程中请勿泄露个人信息，如有疑问请联系客服</span>
                </div>
            `;
            break;
        case 'payok':
            // payok.html 页面不需要页脚信息
            return null;
        default:
            content = `
                <div class="privacy-note">
                    <i class="fas fa-lock"></i>
                    <span>隐私保护: 您的信息已处理完成并从服务器删除</span>
                </div>
            `;
    }
    
    footerInfo.innerHTML = content;
    return footerInfo;
}

// 显示错误提示
function showError(msg) {
    const errDiv = document.createElement('div');
    errDiv.style.cssText = `
        background: rgba(239, 68, 68, 0.1);
        color: var(--error);
        padding: 12px 16px;
        border-radius: var(--radius-md);
        margin: 20px 0;
        display: flex;
        align-items: center;
        gap: 10px;
    `;
    errDiv.innerHTML = `
        <i class="fas fa-exclamation-circle"></i>
        <span>${msg}</span>
    `;
    document.querySelector('.container').prepend(errDiv);
    setTimeout(() => errDiv.remove(), 5000);
}

// 确认对话框（替换原生 confirm）
function showConfirm(message, confirmText = '确定', cancelText = '取消') {
    return new Promise((resolve) => {
        const overlay = document.createElement('div');
        overlay.style.cssText = `
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0, 0, 0, 0.5);
            display: flex;
            justify-content: center;
            align-items: center;
            z-index: 1001;
            animation: fadeIn 0.25s ease;
        `;

        const modal = document.createElement('div');
        modal.style.cssText = `
            background: white;
            border-radius: 16px;
            padding: 32px;
            text-align: center;
            max-width: 380px;
            width: 90%;
            box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);
            animation: slideUp 0.3s ease;
        `;

        modal.innerHTML = `
            <div style="
                width: 64px;
                height: 64px;
                background: linear-gradient(135deg, #F59E0B 0%, #D97706 100%);
                border-radius: 50%;
                display: flex;
                align-items: center;
                justify-content: center;
                margin: 0 auto 20px;
            ">
                <i class="fas fa-exclamation-triangle" style="color: white; font-size: 26px;"></i>
            </div>
            <h3 style="
                color: #111827;
                font-size: 18px;
                font-weight: 600;
                margin: 0 0 24px 0;
                line-height: 1.5;
            ">${message}</h3>
            <div style="display: flex; gap: 12px; justify-content: center;">
                <button id="confirm-cancel-btn" style="
                    background: #F3F4F6;
                    color: #374151;
                    border: 1px solid #E5E7EB;
                    padding: 12px 28px;
                    border-radius: 8px;
                    font-size: 15px;
                    font-weight: 500;
                    cursor: pointer;
                    transition: all 0.2s;
                " onmouseover="this.style.background='#E5E7EB'" onmouseout="this.style.background='#F3F4F6'">
                    ${cancelText}
                </button>
                <button id="confirm-ok-btn" style="
                    background: linear-gradient(135deg, #3B82F6 0%, #2563EB 100%);
                    color: white;
                    border: none;
                    padding: 12px 28px;
                    border-radius: 8px;
                    font-size: 15px;
                    font-weight: 500;
                    cursor: pointer;
                    transition: all 0.2s;
                " onmouseover="this.style.transform='translateY(-1px)'; this.style.boxShadow='0 4px 12px rgba(59, 130, 246, 0.4)'"
                   onmouseout="this.style.transform='translateY(0)'; this.style.boxShadow='none'">
                    ${confirmText}
                </button>
            </div>
        `;

        overlay.appendChild(modal);
        document.body.appendChild(overlay);

        const close = (result) => {
            overlay.remove();
            resolve(result);
        };

        overlay.addEventListener('click', (e) => {
            if (e.target === overlay) close(false);
        });
        modal.querySelector('#confirm-cancel-btn').addEventListener('click', () => close(false));
        modal.querySelector('#confirm-ok-btn').addEventListener('click', () => close(true));
    });
}

// 显示成功提示
function showSuccess(message, subMessage = '') {
    // 创建遮罩层
    const overlay = document.createElement('div');
    overlay.style.cssText = `
        position: fixed;
        top: 0;
        left: 0;
        width: 100%;
        height: 100%;
        background: rgba(0, 0, 0, 0.5);
        display: flex;
        justify-content: center;
        align-items: center;
        z-index: 1000;
        animation: fadeIn 0.3s ease;
    `;

    // 创建弹框
    const modal = document.createElement('div');
    modal.style.cssText = `
        background: white;
        border-radius: 16px;
        padding: 32px;
        text-align: center;
        max-width: 360px;
        width: 90%;
        box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);
        animation: slideUp 0.3s ease;
    `;

    modal.innerHTML = `
        <div style="
            width: 64px;
            height: 64px;
            background: linear-gradient(135deg, #10B981 0%, #059669 100%);
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            margin: 0 auto 20px;
        ">
            <i class="fas fa-check" style="color: white; font-size: 28px;"></i>
        </div>
        <h3 style="
            color: #111827;
            font-size: 20px;
            font-weight: 600;
            margin: 0 0 12px 0;
        ">${message}</h3>
        ${subMessage ? `<p style="
            color: #6B7280;
            font-size: 14px;
            margin: 0 0 24px 0;
            line-height: 1.5;
        ">${subMessage}</p>` : ''}
        <button onclick="this.closest('.success-overlay').remove()" style="
            background: linear-gradient(135deg, #10B981 0%, #059669 100%);
            color: white;
            border: none;
            padding: 12px 32px;
            border-radius: 8px;
            font-size: 16px;
            font-weight: 500;
            cursor: pointer;
            transition: transform 0.2s, box-shadow 0.2s;
        " onmouseover="this.style.transform='translateY(-2px)'; this.style.boxShadow='0 4px 12px rgba(16, 185, 129, 0.4)'" 
        onmouseout="this.style.transform='translateY(0)'; this.style.boxShadow='none'">
            确定
        </button>
    `;

    overlay.className = 'success-overlay';
    overlay.appendChild(modal);
    document.body.appendChild(overlay);

    // 点击遮罩关闭
    overlay.addEventListener('click', (e) => {
        if (e.target === overlay) {
            overlay.remove();
        }
    });

    // 添加动画样式
    if (!document.getElementById('success-animations')) {
        const style = document.createElement('style');
        style.id = 'success-animations';
        style.textContent = `
            @keyframes fadeIn {
                from { opacity: 0; }
                to { opacity: 1; }
            }
            @keyframes slideUp {
                from { 
                    opacity: 0;
                    transform: translateY(20px);
                }
                to { 
                    opacity: 1;
                    transform: translateY(0);
                }
            }
        `;
        document.head.appendChild(style);
    }

    // 3秒后自动关闭
    setTimeout(() => {
        if (overlay.parentNode) {
            overlay.remove();
        }
    }, 3000);
}

// 获取URL参数
function getQueryParam(name) {
    const urlParams = new URLSearchParams(window.location.search);
    return urlParams.get(name);
}

// 导出组件
export {
    renderFooterInfo,
    showError,
    showConfirm,
    showSuccess,
    getQueryParam
};