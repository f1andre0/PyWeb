// ---------------- 1. 安全的 Tailwind 配置 (保持不变) ----------------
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
                            '0%, 100%': {
                                'background-size': '200% 200%',
                                'background-position': 'left center'
                            },
                            '50%': {
                                'background-size': '200% 200%',
                                'background-position': 'right center'
                            },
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

// ---------------- [核心修改] 登录成功/跳转动画 ----------------
// 新增 title 和 subtitle 参数，方便第三方登录时复用动画但修改文字
function showWelcomeAnimation(redirectUrl = '/interface/', title = '登录成功', subtitle = '欢迎回来，正在进入系统...') {
    console.log('播放动画 -> 跳转:', redirectUrl);
    $('#welcome-animation').remove();

    // 注入样式
    const styleId = 'welcome-anim-style-v3';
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

    // 创建遮罩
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

    setTimeout(() => {
        $container.css('opacity', '1');
        $('#redirect-progress').css('width', '100%');
    }, 10);

    setTimeout(() => {
        window.location.href = redirectUrl;
    }, 1600);
}

// ---------------- 消息提示 ----------------
function showMessage(containerSelector, type, message) {
    const $container = $(containerSelector);
    $container.empty();

    const colors = {
        'danger': { bg: '#fee2e2', text: '#991b1b', border: '#fecaca' },
        'success': { bg: '#dcfce7', text: '#166534', border: '#bbf7d0' },
        'warning': { bg: '#fef3c7', text: '#92400e', border: '#fde68a' }
    };
    const c = colors[type] || colors['warning'];

    const $msg = $(`
        <div style="
            padding: 12px 16px; margin-bottom: 16px; border-radius: 8px; font-size: 14px;
            background-color: ${c.bg}; color: ${c.text}; border: 1px solid ${c.border};
            animation: slide-up-fade 0.3s ease-out;
        ">
            ${message}
        </div>
    `);
    $container.append($msg);
    setTimeout(() => $container.fadeOut(300, () => $container.empty().show()), 3000);
}

// ---------------- 主逻辑 ----------------
$(document).ready(function () {
    console.log("Login Script Loaded.");

    // 表单切换
    $("#forgot-password-link").click(function (e) {
        e.preventDefault();
        $("#login-form").hide();
        $("#forgot-password-form").removeClass("hidden").show();
    });
    $("#back-to-login, #back-to-login-link").click(function (e) {
        e.preventDefault();
        $("#forgot-password-form").hide();
        $("#login-form").show();
    });

    // 1. 普通账号登录提交
    $("#login-form-element").submit(function (e) {
        e.preventDefault();
        const username = $("#login-username").val().trim();
        const password = $("#login-password").val().trim();
        const rememberMe = $("#login-remember").is(":checked");
        const $btn = $(this).find('button[type="submit"]');
        const originalText = $btn.html();

        $btn.prop('disabled', true).html('<i class="fas fa-circle-notch fa-spin"></i> 登录中...');

        $.ajax({
            url: '/login/',
            method: 'POST',
            headers: { 'X-CSRFToken': getCookie('csrftoken') },
            data: {
                username: username,
                password: password,
                remember: rememberMe ? 'on' : '',
                next: '/interface'
            },
            dataType: 'json',
            success: function (data) {
                if (data.status === 'ok' || data.code === 0) {
                    // 普通登录成功，使用默认文案
                    showWelcomeAnimation(data.redirect || '/');
                } else {
                    showMessage('#login-floating-message-container', 'danger', data.msg || '用户名或密码错误');
                    $btn.prop('disabled', false).html(originalText);
                }
            },
            error: function (xhr) {
                if (xhr.status === 200 && xhr.responseText) {
                     window.location.href = '/interface';
                } else {
                    showMessage('#login-floating-message-container', 'danger', '登录失败: ' + (xhr.responseJSON?.msg || '服务器错误'));
                    $btn.prop('disabled', false).html(originalText);
                }
            }
        });
    });

    // 2. 发送验证码
    $('#send-code-btn').click(function(e) {
        e.preventDefault();
        const $btn = $(this);
        if ($btn.prop('disabled')) return;
        const email = $("#reset-email").val().trim();
        if (!email) { showMessage('#fp-floating-message-container', 'warning', '请输入邮箱'); return; }

        $btn.prop('disabled', true).text('发送中...');
        $.ajax({
            url: '/forgetPasswordCode/', method: 'POST',
            headers: { 'X-CSRFToken': getCookie('csrftoken') },
            data: { email: email },
            success: function(data) {
                if(data.status === 'ok') {
                    showMessage('#fp-floating-message-container', 'success', '验证码已发送');
                    let count = 60;
                    const timer = setInterval(() => {
                        if(--count <= 0) { clearInterval(timer); $btn.text('发送验证码').prop('disabled', false); }
                        else { $btn.text(count + 's'); }
                    }, 1000);
                } else {
                    showMessage('#fp-floating-message-container', 'warning', data.message);
                    $btn.text('发送验证码').prop('disabled', false);
                }
            },
            error: function() {
                showMessage('#fp-floating-message-container', 'danger', '请求失败');
                $btn.text('发送验证码').prop('disabled', false);
            }
        });
    });

    // 3. 重置密码
    $("#forgot-password-form-element").submit(function(e) {
        e.preventDefault();
        const formData = {
            email: $("#reset-email").val(),
            code: $("#reset-code").val(),
            new_password1: $("#reset-password1").val(),
            new_password2: $("#reset-password2").val()
        };
        const $btn = $(this).find('button[type="submit"]');
        $btn.prop('disabled', true).text('重置中...');

        $.ajax({
            url: '/forget-password-api/', method: 'POST',
            headers: { 'X-CSRFToken': getCookie('csrftoken') },
            contentType: 'application/json',
            data: JSON.stringify(formData),
            success: function(data) {
                if(data.status === 'ok') {
                    showMessage('#fp-floating-message-container', 'success', '重置成功，即将跳转');
                    setTimeout(() => window.location.href = '/login/', 1500);
                } else {
                    showMessage('#fp-floating-message-container', 'warning', data.message);
                    $btn.prop('disabled', false).text('重置密码');
                }
            },
            error: function() {
                showMessage('#fp-floating-message-container', 'danger', '网络错误');
                $btn.prop('disabled', false).text('重置密码');
            }
        });
    });

    // 4. 第三方登录逻辑
    $('.social-btn').on('click', function () {
        var btn = $(this);
        var type = btn.data('type'); // qq 或 github
        var next = '/interface/'; // 登录成功后的跳转地址

        // 视觉反馈
        btn.css('transform', 'scale(0.95)');
        setTimeout(() => btn.css('transform', 'scale(1)'), 150);

        // 防止重复点击
        btn.addClass('opacity-60 pointer-events-none');

        $.ajax({
            url: '/oauth/oauthlogin/',
            type: 'GET',
            data: {
                type: type,
                next: next
            },
            headers: {'X-Requested-With': 'XMLHttpRequest'},
            success: function (response) {
                if (response.authorize_url) {
                    // 【修改点】：不直接跳转，而是调用动画
                    // 将文案修改为 “正在跳转”，避免误导用户以为已经登录成功
                    showWelcomeAnimation(response.authorize_url, '正在跳转', '即将前往授权页面...');
                } else {
                    showMessage('#login-floating-message-container', 'warning', '未获取到授权地址，请重试');
                    btn.removeClass('opacity-60 pointer-events-none');
                }
            },
            error: function () {
                showMessage('#login-floating-message-container', 'danger', '社交登录请求失败，请稍后重试');
                btn.removeClass('opacity-60 pointer-events-none');
            }
        });
    });
});