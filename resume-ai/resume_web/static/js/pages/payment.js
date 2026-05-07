import { KEYS, renderPageFooter } from '../shared.js';
import { getToken, getMemberInfo, clearToken, createOrder, baseUrl } from '../api.js';
import { showError, getQueryParam } from '../components.js';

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
        const resumeText = sessionStorage.getItem(KEYS.RESUME_TEXT);
        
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



document.addEventListener('DOMContentLoaded', initPaymentPage);
