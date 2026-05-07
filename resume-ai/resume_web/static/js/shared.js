/**
 * shared.js — 跨页面共享：keys + 反馈 + 页脚
 */
import { submitFeedback } from './api.js';
import { renderFooterInfo } from './components.js';

// sessionStorage keys — 集中声明，禁止各处用裸字符串
export const KEYS = {
  TOKEN: 'access_token',
  DIAGNOSE_RESULT: 'diagnoseResult',
  DIAGNOSE_REMAIN: 'diagnoseRemain',
  RESUME_TEXT: 'resumeText',
  JOB_DESCRIPTION: 'jobDescription',
  OPTIMIZE_REMAIN: 'optimizeRemain',
  OPTIMIZE_VERSION: 'optimizeVersion',
  IS_STREAMING: 'isStreaming',
  FROM_PAGE: 'fromPage',
  FEEDBACK_DIAGNOSE: 'feedback_diagnose',
  FEEDBACK_OPTIMIZE: 'feedback_optimize',
  FEEDBACK_PREFIX: 'feedback_',
  OPTIMIZED_TEXT: 'optimizedText'
};

// 用户反馈（全局，供页面 onclick 调用）
window._doFeedback = async function(type, rating, btn) {
  const bar = document.getElementById('feedbackBar');
  if (!bar) return;
  const actions = bar.querySelector('#feedbackActions');
  const thanks = bar.querySelector('#feedbackThanks');

  try {
    await submitFeedback(type, rating);
    if (actions) actions.style.display = 'none';
    if (thanks) thanks.style.display = 'block';
    sessionStorage.setItem(KEYS.FEEDBACK_PREFIX + type, '1');
  } catch (_) {
    // 静默失败
  }
};

export function renderPageFooter(pageType) {
  const container = document.querySelector('.container');
  if (container) {
    const footerInfo = renderFooterInfo(pageType);
    if (footerInfo) {
      const footerContainer = document.getElementById('footerContainer');
      if (footerContainer) {
        footerContainer.innerHTML = '';
        footerContainer.appendChild(footerInfo);
      } else {
        container.appendChild(footerInfo);
      }
    }
  }
}
