import { KEYS, renderPageFooter } from '../shared.js';
import { getToken, getMemberInfo, clearToken } from '../api.js';
import { showError } from '../components.js';

// 诊断页面初始化
function initDiagnosePage() {
    // 获取诊断结果和简历文本
    const diagnoseResultStr = sessionStorage.getItem(KEYS.DIAGNOSE_RESULT);
    const resumeText = sessionStorage.getItem(KEYS.RESUME_TEXT);
    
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
            sessionStorage.setItem(KEYS.DIAGNOSE_REMAIN, info.diagnose_remain);
            sessionStorage.setItem(KEYS.OPTIMIZE_REMAIN, info.optimize_remain);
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
                const resumeText = sessionStorage.getItem(KEYS.RESUME_TEXT);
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
                sessionStorage.setItem(KEYS.RESUME_TEXT, resumeText);
                sessionStorage.setItem(KEYS.OPTIMIZE_VERSION, 'A');
                sessionStorage.setItem(KEYS.IS_STREAMING, 'true');
                
                console.log('准备跳转到 optimization.html');
                // 直接跳转到优化页面
                window.location.href = 'optimization.html';
            } else {
                console.log('优化次数不足，跳转到 payment.html');
                // 存储当前页面来源，以便支付成功后跳转回来
                sessionStorage.setItem(KEYS.FROM_PAGE, 'diagnose');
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

    // 显示反馈栏（仅登录用户 + 未评价过）
    if (getToken() && !sessionStorage.getItem(KEYS.FEEDBACK_DIAGNOSE)) {
        const fb = document.getElementById('feedbackBar');
        if (fb) fb.style.display = 'block';
    }
}


document.addEventListener('DOMContentLoaded', initDiagnosePage);
