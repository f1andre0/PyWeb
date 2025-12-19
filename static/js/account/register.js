// ---------------- 1. 安全的 Tailwind 配置 (UI 样式支持) ----------------

try {
    if (window.tailwind) {
        tailwind.config = {
            theme: {
                extend: {
                    fontFamily: {
                        sans: ['"Plus Jakarta Sans"', '"Noto Sans SC"', 'sans-serif'],
                    },
                    colors: {
                        brand: {
                            50: '#f0f9ff', 100: '#e0f2fe', 500: '#0ea5e9',
                            600: '#0284c7', 700: '#0369a1', 900: '#0c4a6e',
                        }
                    },
                    animation: {
                        'float': 'float 6s ease-in-out infinite',
                        'float-delayed': 'float 6s ease-in-out 3s infinite',
                        'fade-in-up': 'fadeInUp 0.6s cubic-bezier(0.16, 1, 0.3, 1)',
                        'gradient-xy': 'gradient-xy 15s ease infinite',
                    },
                    keyframes: {
                        float: {
                            '0%, 100%': { transform: 'translateY(0)' },
                            '50%': { transform: 'translateY(-20px)' },
                        },
                        fadeInUp: {
                            '0%': { opacity: '0', transform: 'translateY(20px)' },
                            '100%': { opacity: '1', transform: 'translateY(0)' },
                        },
                        'gradient-xy': {
                            '0%, 100%': { 'background-position': 'left center' },
                            '50%': { 'background-position': 'right center' },
                        }
                    }
                }
            }
        }
    }
} catch (e) {
    console.error('Tailwind 配置错误:', e);
}

// ---------------- CSRF 工具函数 ----------------
function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}

// ---------------- 成功动画组件 ----------------
function showWelcomeAnimation(redirectUrl = '/login/', title = '注册成功', subtitle = '正在跳转至登录页面...') {
    $('#welcome-animation').remove();

    // 注入动画样式
    const styleId = 'welcome-anim-style-reg';
    if (!$('#' + styleId).length) {
        const css = `
            @keyframes draw-circle { 0% { stroke-dashoffset: 166; } 100% { stroke-dashoffset: 0; } }
            @keyframes draw-check { 0% { stroke-dashoffset: 48; opacity: 0; } 100% { stroke-dashoffset: 0; opacity: 1; } }
            @keyframes slide-up-fade { 0% { opacity: 0; transform: translateY(20px); } 100% { opacity: 1; transform: translateY(0); } }
            .anim-draw-circle { stroke-dasharray: 166; stroke-dashoffset: 166; animation: draw-circle 0.6s cubic-bezier(0.65, 0, 0.45, 1) forwards; }
            .anim-draw-check { stroke-dasharray: 48; stroke-dashoffset: 48; animation: draw-check 0.4s cubic-bezier(0.65, 0, 0.45, 1) 0.4s forwards; }
            .anim-text-enter { animation: slide-up-fade 0.5s ease-out 0.3s forwards; opacity: 0; }
        `;
        $('head').append(`<style id="${styleId}">${css}</style>`);
    }

    // 创建遮罩 DOM
    const $container = $(`
        <div id="welcome-animation" style="
            position: fixed !important; top: 0; left: 0; width: 100%; height: 100%;
            z-index: 2147483647 !important;
            background-color: rgba(255, 255, 255, 0.98);
            display: flex; flex-direction: column; align-items: center; justify-content: center;
            opacity: 0; transition: opacity 0.3s ease-out;
        ">
            <div style="width: 100px; height: 100px; margin-bottom: 20px; color: #10b981;">
                <svg viewBox="0 0 52 52" style="width:100%; height:100%;">
                    <circle class="anim-draw-circle" cx="26" cy="26" r="25" fill="none" stroke="currentColor" stroke-width="2"/>
                    <path class="anim-draw-check" fill="none" stroke="currentColor" stroke-width="3" d="M14.1 27.2l7.1 7.2 16.7-16.8"/>
                </svg>
            </div>
            <div class="anim-text-enter" style="text-align: center;">
                <h2 style="font-size: 28px; font-weight: 700; color: #1f2937; margin-bottom: 8px;">${title}</h2>
                <p style="font-size: 16px; color: #6b7280;">${subtitle}</p>
            </div>
            <div id="redirect-progress" style="
                position: absolute; bottom: 0; left: 0; height: 4px;
                background: linear-gradient(to right, #3b82f6, #8b5cf6);
                width: 0%; transition: width 1.5s linear;
            "></div>
        </div>
    `);

    $('body').append($container);

    // 触发动画
    setTimeout(() => {
        $container.css('opacity', '1');
        $('#redirect-progress').css('width', '100%');
    }, 10);

    // 延迟跳转
    setTimeout(() => {
        window.location.href = redirectUrl;
    }, 1600);
}

// ---------------- 业务逻辑主入口 ----------------
$(document).ready(function () {
    console.log("Register Script Loaded (Custom Logic Adapted).");

    let hideTimer = null;
    const $container = $('#register-floating-message-container');
    const $form = $('#register-form-element');
    const $submitBtn = $form.find('button[type="submit"]');

    // 显示消息（适配你的逻辑 + 新的 UI 样式）
    function showMessage(message, type = 'danger', autoHideDelay = 2000) {
        if (hideTimer) clearTimeout(hideTimer);
        $container.empty();

        // 颜色映射：将 bootstrap 类或 error 映射到我们的设计颜色
        const colors = {
            'danger': { bg: '#fee2e2', text: '#991b1b', border: '#fecaca' },
            'error': { bg: '#fee2e2', text: '#991b1b', border: '#fecaca' }, // 兼容你的 'error' 类型
            'success': { bg: '#dcfce7', text: '#166534', border: '#bbf7d0' },
            'warning': { bg: '#fef3c7', text: '#92400e', border: '#fde68a' }
        };
        const c = colors[type] || colors['danger'];

        const html = `
            <div class="alert" style="
                padding: 12px 16px; margin-bottom: 16px; border-radius: 8px; font-size: 14px;
                background-color: ${c.bg}; color: ${c.text}; border: 1px solid ${c.border};
                animation: slide-up-fade 0.3s ease-out;
                text-align: center;
            ">
                ${message}
            </div>
        `;

        $container.html(html);

        hideTimer = setTimeout(() => {
            $container.children().fadeOut(300, function() {
                $(this).remove();
            });
        }, autoHideDelay);
    }

    // 表单提交处理
    $form.on('submit', function (e) {
        e.preventDefault();

        // 1. 获取数据
        const username = $('#register-username').val().trim();
        const email = $('#register-email').val().trim();
        const password1 = $('#register-password1').val().trim();
        const password2 = $('#register-password2').val().trim();
        const csrfToken = getCookie('csrftoken');

        // 2. 前端校验 (保留你的逻辑)
        if (!username) { showMessage('请输入用户名', 'warning'); return; }
        if (!email) { showMessage('请输入邮箱', 'warning'); return; }
        if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) { showMessage('邮箱格式不正确', 'warning'); return; }
        if (!password1) { showMessage('请输入密码', 'warning'); return; }
        if (password1.length < 6) { showMessage('密码至少6位', 'warning'); return; }
        if (password1 !== password2) { showMessage('两次密码输入不一致', 'warning'); return; }

        // 3. 防重复提交 & UI 状态
        const originalText = $submitBtn.html();
        $submitBtn.prop('disabled', true).html('<i class="fas fa-circle-notch fa-spin mr-2"></i> 注册中...');

        // 4. AJAX 提交 (保留你的接口地址和参数名)
        $.ajax({
            url: '/register/',
            method: 'POST',
            headers: { 'X-CSRFToken': csrfToken },
            data: {
                username: username,
                email: email,
                password1: password1, // 使用你代码中的参数名
                password2: password2
            },
            dataType: 'json', // 显式声明期待 JSON
            success: function (resp) {
                // 兼容你的成功判断逻辑
                if (resp.status === 'ok' && resp.redirect_url) {
                    // 成功：调用全屏动画
                    showWelcomeAnimation(resp.redirect_url, '注册成功', '即将跳转...');
                } else {
                    // 业务失败
                    showMessage(resp.message || '注册失败，请稍后重试', 'danger');
                    $submitBtn.prop('disabled', false).html(originalText); // 这里的 originalText 通常是 "立即注册"
                }
            },
            error: function (xhr) {
                $submitBtn.prop('disabled', false).html(originalText);

                let messages = [];
                const resp = xhr.responseJSON;

                // 错误解析逻辑 (保留你的增强版解析)
                if (resp?.errors) {
                    for (const field in resp.errors) {
                        const fieldErrors = resp.errors[field];
                        if (Array.isArray(fieldErrors)) {
                            fieldErrors.forEach(err => {
                                if (err.message) messages.push(err.message);
                            });
                        }
                    }
                }

                if (messages.length > 0) {
                    showMessage(messages.join('<br>'), 'danger', 3000); // 多条错误延长显示时间
                } else if (resp?.message) {
                    showMessage(resp.message, 'danger');
                } else {
                    showMessage('网络错误，请检查后重试', 'danger');
                }
            }
        });
    });
});