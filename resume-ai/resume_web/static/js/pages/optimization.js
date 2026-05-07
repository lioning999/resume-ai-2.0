import { KEYS, renderPageFooter } from '../shared.js';
import { getToken, getMemberInfo, clearToken, optimizeResumeStream } from '../api.js';
import { showError } from '../components.js';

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
    const storedOptimizedText = sessionStorage.getItem(KEYS.OPTIMIZED_TEXT);
    const isStreaming = sessionStorage.getItem(KEYS.IS_STREAMING) === 'true';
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
                
                const jobDescription = sessionStorage.getItem(KEYS.JOB_DESCRIPTION) || '';
                const diagnoseResult = (() => {
                    try {
                        const raw = sessionStorage.getItem(KEYS.DIAGNOSE_RESULT);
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
                        sessionStorage.setItem(KEYS.OPTIMIZED_TEXT, optimizedResumeText);
                        sessionStorage.setItem(KEYS.OPTIMIZE_REMAIN, optimizeRemain);
                        
                        // 显示完成信息（移除光标）
                        if (renderTimer) clearTimeout(renderTimer);
                        optimizedContent.innerHTML = formatResumeText(optimizedResumeText, true);
                        lastRenderText = optimizedResumeText;
                        optimizedContent.scrollTop = optimizedContent.scrollHeight;

                        // 显示反馈栏（仅登录用户 + 未评价过）
                        if (getToken() && !sessionStorage.getItem(KEYS.FEEDBACK_OPTIMIZE)) {
                            const fb = document.getElementById('feedbackBar');
                            if (fb) fb.style.display = 'block';
                        }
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
        let storedOptimizedText = sessionStorage.getItem(KEYS.OPTIMIZED_TEXT);
        const isStreaming = sessionStorage.getItem(KEYS.IS_STREAMING) === 'true';
        const resumeText = sessionStorage.getItem(KEYS.RESUME_TEXT);
        const version = sessionStorage.getItem(KEYS.OPTIMIZE_VERSION) || 'A';
        const jobDescription = sessionStorage.getItem(KEYS.JOB_DESCRIPTION) || '';
        const diagnoseResult = (() => {
            try {
                const raw = sessionStorage.getItem(KEYS.DIAGNOSE_RESULT);
                return raw ? JSON.parse(raw) : null;
            } catch (_) { return null; }
        })();
        const fixList = extractFixList(diagnoseResult);

        if (isStreaming && resumeText) {
            // 清除 streaming 标记
            sessionStorage.removeItem(KEYS.IS_STREAMING);
            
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

            // 显示反馈栏（仅登录用户 + 未评价过）
            if (getToken() && !sessionStorage.getItem(KEYS.FEEDBACK_OPTIMIZE)) {
                const fb = document.getElementById('feedbackBar');
                if (fb) fb.style.display = 'block';
            }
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


document.addEventListener('DOMContentLoaded', initOptimizationPage);
