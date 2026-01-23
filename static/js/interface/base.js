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
                'slide-up': 'slideUp 0.3s ease-out forwards',
                'fade-in': 'fadeIn 0.2s ease-out forwards',
            },
            keyframes: {
                float: {
                    '0%, 100%': {transform: 'translateY(0)'},
                    '50%': {transform: 'translateY(-10px)'},
                },
                slideUp: {
                    '0%': {transform: 'translateY(20px)', opacity: '0'},
                    '100%': {transform: 'translateY(0)', opacity: '1'},
                },
                fadeIn: {
                    '0%': {opacity: '0'},
                    '100%': {opacity: '1'},
                }
            }
        }
    }
}
// ================== 1. 基础交互逻辑 ==================
const sidebar = document.getElementById('cs-sidebar');
const overlay = document.getElementById('cs-sidebar-overlay');
const toggleBtn = document.getElementById('cs-mobile-toggle');
const miniToggleBtn = document.getElementById('cs-mini-toggle-btn');
const miniToggleIcon = document.getElementById('cs-mini-toggle-icon');
let isMiniMode = false;

function toggleSidebar() {
    const isClosed = sidebar.classList.contains('-translate-x-full');
    if (isClosed) {
        sidebar.classList.remove('-translate-x-full');
        overlay.classList.remove('hidden');
        document.body.style.overflow = 'hidden';
    } else {
        sidebar.classList.add('-translate-x-full');
        overlay.classList.add('hidden');
        document.body.style.overflow = '';
    }
}

if (toggleBtn) toggleBtn.addEventListener('click', toggleSidebar);
if (overlay) overlay.addEventListener('click', toggleSidebar);

if (miniToggleBtn) {
    miniToggleBtn.addEventListener('click', function () {
        isMiniMode = !isMiniMode;
        if (isMiniMode) {
            sidebar.classList.add('cs-mini-active');
            miniToggleIcon.style.transform = 'rotate(180deg)';
            document.querySelectorAll('.cs-sidebar-submenu.open').forEach(el => {
                el.style.maxHeight = null;
                el.classList.remove('open');
                if (el.previousElementSibling) el.previousElementSibling.classList.remove('active');
            });
        } else {
            sidebar.classList.remove('cs-mini-active');
            miniToggleIcon.style.transform = 'rotate(0deg)';
        }
    });
}

function toggleSidebarMenu(btn) {
    if (isMiniMode) {
        isMiniMode = false;
        sidebar.classList.remove('cs-mini-active');
        miniToggleIcon.style.transform = 'rotate(0deg)';
        setTimeout(() => performMenuToggle(btn), 100);
    } else {
        performMenuToggle(btn);
    }
}

function performMenuToggle(btn) {
    const submenu = btn.nextElementSibling;
    if (submenu.classList.contains('open')) {
        submenu.style.maxHeight = null;
        submenu.classList.remove('open');
        btn.classList.remove('active');
    } else {
        document.querySelectorAll('.cs-sidebar-submenu.open').forEach(el => {
            el.style.maxHeight = null;
            el.classList.remove('open');
            if (el.previousElementSibling) el.previousElementSibling.classList.remove('active');
        });
        submenu.classList.add('open');
        submenu.style.maxHeight = submenu.scrollHeight + "px";
        btn.classList.add('active');
    }
}


/////  SSE通知 /////
let notifications = [];
let notifExpanded = false;
let activePopoverId = null; // 新增：记录当前打开的悬浮框ID
let globalSseSource = null; // 新增：全局SSE连接对象，防止重复连接

// DOM 元素
const listContainer = document.getElementById('cs-notification-list');
const badge = document.getElementById('cs-notif-badge');

// ==========================================
// 工具函数：获取cookie中对应name的值
// ==========================================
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

// ==========================================
// 工具函数：人性化时间显示
// ==========================================
function timeAgo(dateString) {
    const date = new Date(dateString);
    const now = new Date();
    const seconds = Math.floor((now - date) / 1000);

    let interval = seconds / 31536000;
    if (interval > 1) return Math.floor(interval) + "年前";
    interval = seconds / 2592000;
    if (interval > 1) return Math.floor(interval) + "个月前";
    interval = seconds / 86400;
    if (interval > 1) return Math.floor(interval) + "天前";
    interval = seconds / 3600;
    if (interval > 1) return Math.floor(interval) + "小时前";
    interval = seconds / 60;
    if (interval > 1) return Math.floor(interval) + "分钟前";
    return "刚刚";
}

/// 根据SSE传送过来的data中的type字段得到对应装饰字段
function getStyleByType(type) {
    switch (type) {
        case 'comment': return { source: '收到评论', color: 'bg-blue-500' };
        case 'system': return { source: '系统通知', color: 'bg-red-500' };
        case 'like': return { source: '收到点赞', color: 'bg-pink-500' };
        default: return { source: '新消息', color: 'bg-indigo-500' };
    }
}

// ==========================================
// 1. 初始化逻辑
// ==========================================
// HTML完全解析
window.addEventListener("DOMContentLoaded", () => {
    loadUnreadNotifications(); // 离线时推送搜集展示
    initSSE();  // SSE连接初始化
});

// 离线通知推送
function loadUnreadNotifications() {
    fetch('/server/api/unread/')
        .then(response => response.json())
        .then(data => {
            const rawList = data.notifications || data;  // 得到原始数据列表
            // 检查提取的数据是否是为一个数组
            if (Array.isArray(rawList)) {
                // 将转换后的新数组赋值给一个名为 notifications 的变量, 数据规范化
                notifications = rawList.map(item => ({
                    id: item.notif_id,
                    title: item.title,
                    content: item.content,
                    created_at: item.created_at,
                    type: item.type,
                    read: false
                }));
                renderNotifications();
            }
        })
        .catch(err => console.error("加载消息失败:", err));
}

// ==========================================
// 2. SSE 实时连接
// ==========================================
function initSSE() {
    if (!window.EventSource) return;

    if (globalSseSource &&
        (globalSseSource.readyState === EventSource.OPEN ||
        globalSseSource.readyState === EventSource.CONNECTING)) {
        console.log("SSE 连接已存在，跳过初始化");
        return;
    }

    const sseUrl = "/sse/notify/";
    let retryTimer = null;

    function connect() {
        if (globalSseSource) {
            globalSseSource.close();
        }

        const evtSource = new EventSource(sseUrl);
        globalSseSource = evtSource;

        evtSource.addEventListener('open', () => {
            console.log("SSE 连接成功");
            if (retryTimer) clearTimeout(retryTimer);
        });

        // 通知事件
        evtSource.addEventListener("notification", (event) => {
            try {
                const data = JSON.parse(event.data);
                handleNotificationMessage(data);
            } catch (e) {
                console.error("notification 解析失败:", e, event.data);
            }
        });

        // 已读事件
        evtSource.addEventListener("readSync", (event) => {
            try {
                const data = JSON.parse(event.data);
                handleReadSyncMessage(data);
            } catch (e) {
                console.error("readSync 解析失败:", e, event.data);
            }
        });

        // 无 event 字段默认走 message
        evtSource.addEventListener("message", (event) => {
            if (!event.data)
                return;
            console.warn("收到未知事件 message:", event.data);
        });

        evtSource.onerror = (err) => {
            if (evtSource.readyState !== EventSource.CLOSED) {
                console.warn("SSE 连接中断，准备重连...", err);
            }
            evtSource.close();
            retryTimer = setTimeout(connect, 3000);
        };
    }

    connect();
}


// =====================================================
// 🕹业务处理方法
// =====================================================

// 处理新增通知
function handleNotificationMessage(data) {
    if (!data.notif_id)
        return;

    if (notifications.some(n => n.id === data.notif_id))
        return;

    notifications.unshift({
        id: data.notif_id,
        title: data.title,
        content: data.content,
        created_at: data.created_at || new Date().toISOString(),
        type: data.type,
        read: false
    });

    renderNotifications();
}

// 处理已读同步
function handleReadSyncMessage(data) {
    notifications = notifications.filter(n => n.id !== data.notif_id);
    renderNotifications();
}

// ==========================================
// 3. 渲染 UI
// ==========================================
function renderNotifications() {
    const listContainer = document.getElementById('cs-notification-list');

    // 获取徽标元素
    const badgeOutside = document.getElementById('cs-notif-badge');       // 外部红点
    const countInside = document.getElementById('cs-notif-count-inside'); // 内部数字

    listContainer.innerHTML = '';

    const count = notifications.length;

    // ============================================================
    // 1. 徽标状态逻辑 (外部只显示点，内部显示数字)
    // ============================================================
    if (count > 0) {
        if (badgeOutside) badgeOutside.classList.remove('hidden');
        if (countInside) {
            countInside.classList.remove('hidden');
            countInside.textContent = count > 99 ? '99+' : `${count}条`;
        }
    } else {
        if (badgeOutside) badgeOutside.classList.add('hidden');
        if (countInside) countInside.classList.add('hidden');
    }

    // ============================================================
    // 2. 空状态渲染
    // ============================================================
    if (count === 0) {
        listContainer.innerHTML = `
            <div class="p-8 text-center text-slate-400 flex flex-col items-center">
                <i class="far fa-bell-slash text-3xl mb-3 opacity-50"></i>
                <p class="text-sm">暂时没有新通知</p>
            </div>`;
        return;
    }

    // ============================================================
    // 3. 列表项渲染 (恢复了点击事件)
    // ============================================================
    notifications.forEach(item => {
        // 尝试获取样式，如果 helper 函数不存在则给默认值，防止报错
        const style = (typeof getStyleByType === 'function')
            ? getStyleByType(item.type)
            : { color: 'bg-blue-500', source: '系统' };

        const timeDisplay = (typeof timeAgo === 'function')
            ? timeAgo(item.created_at)
            : item.created_at;

        const div = document.createElement('div');
        // 保持样式一致
        div.className = `p-3 rounded-xl bg-white hover:bg-slate-50 border-b border-slate-100 last:border-0 relative group cursor-pointer transition-all duration-200`;

        // ★★★ 关键修复：恢复点击触发详情弹窗 ★★★
        div.onclick = (e) => {
            // 如果点击的是删除按钮，不触发详情
            if(e.target.closest('button')) return;

            // 调用你原有的 toggleDetailPopover 函数
            if (typeof toggleDetailPopover === 'function') {
                toggleDetailPopover(e, item);
            } else {
                console.warn("toggleDetailPopover function is missing");
            }
        };

        div.innerHTML = `
            <div class="flex gap-3 items-start">
                <div class="w-2 h-2 mt-1.5 rounded-full ${style.color} shrink-0 shadow-sm"></div>
                
                <div class="flex-1 min-w-0">
                    <p class="text-sm font-medium text-slate-800 truncate title-text"></p>
                    
                    <div class="flex items-center gap-2 mt-1">
                        <span class="text-xs text-slate-400">${timeDisplay}</span>
                        <span class="text-xs text-slate-300">•</span>
                        <span class="text-xs text-slate-500">${style.source}</span>
                    </div>
                </div>

                <button onclick="removeNotification(event, ${item.id})" 
                    class="w-6 h-6 flex items-center justify-center rounded-full text-slate-300 hover:text-green-600 hover:bg-green-50 opacity-0 group-hover:opacity-100 transition-all" 
                    title="标为已读">
                    <i class="fas fa-check text-xs"></i>
                </button>
            </div>
        `;

        // 安全填充文本，防止 XSS
        div.querySelector('.title-text').textContent = item.title;

        listContainer.appendChild(div);
    });
}

window.expandNotifications = (e) => { e?.stopPropagation(); notifExpanded = true; renderNotifications(); }
window.collapseNotifications = (e) => { e?.stopPropagation(); notifExpanded = false; renderNotifications(); }

// ==========================================
// 4. 修改后：详情悬浮框 (Side Popover) 逻辑
// ==========================================
let activeTriggerElement = null; // 新增：保存当前触发弹窗的DOM元素，用于位置跟随

function toggleDetailPopover(event, item) {
    // 阻止事件冒泡，防止触发 document 的关闭监听
    event.stopPropagation();

    const popoverId = 'cs-notif-popover';
    const existingPopover = document.getElementById(popoverId);

    // 1. 如果点击的是同一个条目，则关闭它
    if (existingPopover && activePopoverId === item.id) {
        closeDetailPopover();
        return;
    }

    // 2. 先清理旧的
    closeDetailPopover(); // 确保清理干净旧的监听器和元素

    activePopoverId = item.id;
    activeTriggerElement = event.currentTarget; // 保存触发点击的那个 li/div 元素

    // 3. 创建新的悬浮框
    const popover = document.createElement('div');
    popover.id = popoverId;
    // 保持 fixed 定位，但移除 animate-fade-in 以免移动时闪烁，改用 CSS transition 处理透明度
    popover.className = `fixed z-[9999] w-72 bg-white rounded-xl shadow-xl border border-slate-200 flex flex-col overflow-hidden transition-opacity duration-200 opacity-0`;

    const style = getStyleByType(item.type);
    const timeDisplay = timeAgo(item.created_at);

    // 4. 填充内容 (已移除底部的"查看来源"按钮)
    popover.innerHTML = `
        <div class="px-4 py-3 bg-slate-50 border-b border-slate-100 flex justify-between items-start">
            <div>
                <h4 class="text-sm font-bold text-slate-800 break-words line-clamp-2" id="cs-pop-title"></h4>
                <div class="flex items-center gap-2 mt-1">
                    <span class="w-1.5 h-1.5 rounded-full ${style.color}"></span>
                    <span class="text-xs text-slate-500">${style.source} • ${timeDisplay}</span>
                </div>
            </div>
            <button id="cs-pop-close-btn" class="text-slate-400 hover:text-slate-600 -mr-1 p-1">
                <i class="fas fa-times"></i>
            </button>
        </div>
        
        <div class="p-4 max-h-60 overflow-y-auto custom-scrollbar">
            <p class="text-sm text-slate-600 whitespace-pre-wrap leading-relaxed break-words" id="cs-pop-content"></p>
        </div>
    `;

    // 注入文本
    popover.querySelector('#cs-pop-title').textContent = item.title;
    popover.querySelector('#cs-pop-content').textContent = item.content;

    // 绑定内部关闭按钮事件
    const closeBtn = popover.querySelector('#cs-pop-close-btn');
    closeBtn.onclick = (e) => {
        e.stopPropagation(); // 阻止冒泡
        closeDetailPopover();
    };

    document.body.appendChild(popover);

    // 5. 初始化位置并显示
    updatePopoverPosition();

    // 稍微延迟一点显示以触发 transition 动画
    requestAnimationFrame(() => {
        popover.classList.remove('opacity-0');
    });

    // 6. 添加全局监听器以处理位置跟随和外部点击关闭
    // 'true' (useCapture) 使得即使是内部 div 的滚动也能被捕获到
    window.addEventListener('resize', updatePopoverPosition);
    window.addEventListener('scroll', updatePopoverPosition, true);
    document.addEventListener('click', closePopoverOutside);
}

// 核心位置计算函数
function updatePopoverPosition() {
    const popover = document.getElementById('cs-notif-popover');
    if (!popover || !activeTriggerElement) return;

    const rect = activeTriggerElement.getBoundingClientRect();
    const popoverRect = popover.getBoundingClientRect();

    const gap = 12; // 悬浮框与列表项之间的间距
    const viewportWidth = window.innerWidth;
    const viewportHeight = window.innerHeight;

    let topPos = rect.top;
    let leftPos;

    // --- 垂直定位逻辑 ---
    // 如果底部空间不够，就向上偏移，否则默认顶部对齐
    if (topPos + popoverRect.height > viewportHeight) {
        // 尝试底部对齐
        topPos = rect.bottom - popoverRect.height;
        // 如果还是超出顶部，则简单地贴底
        if (topPos < 0) topPos = viewportHeight - popoverRect.height - 10;
    }

    // --- 水平定位逻辑 ---
    // 优先放在左侧 (列表项的左边)
    if (rect.left - popoverRect.width - gap > 0) {
        leftPos = rect.left - popoverRect.width - gap;
    }
    // 左侧空间不够，尝试放在右侧
    else {
        leftPos = rect.right + gap;
    }

    // 防止溢出屏幕右边界
    if (leftPos + popoverRect.width > viewportWidth) {
        leftPos = viewportWidth - popoverRect.width - 10;
    }

    popover.style.top = `${topPos}px`;
    popover.style.left = `${leftPos}px`;
}

function closeDetailPopover() {
    const popover = document.getElementById('cs-notif-popover');
    if (popover) {
        popover.remove();
    }
    activePopoverId = null;
    activeTriggerElement = null;

    // 移除相关监听器，防止内存泄漏和性能损耗
    window.removeEventListener('resize', updatePopoverPosition);
    window.removeEventListener('scroll', updatePopoverPosition, true);
    document.removeEventListener('click', closePopoverOutside);
}

function closePopoverOutside(e) {
    const popover = document.getElementById('cs-notif-popover');

    // 如果点击目标不在悬浮框内，也不在触发列表项内，则关闭
    if (popover &&
        !popover.contains(e.target) &&
        !e.target.closest('#cs-notification-list')) { // 这里假设你的列表容器ID是这个
        closeDetailPopover();
    }
}

// ==========================================
// 5. 交互动作 (标为已读)
// ==========================================
window.removeNotification = async function (e, id) {
    if(e) e.stopPropagation();

    const oldList = [...notifications];
    notifications = notifications.filter(n => n.id !== id);
    renderNotifications();
    closeDetailPopover(); // 如果当前开着详情框，也顺便关掉

    try {
        const response = await fetch(`/server/mark_read/${id}/`, {
            method: 'POST',
            headers: {
                'X-CSRFToken': getCookie('csrftoken'),
                'Content-Type': 'application/json'
            }
        });
        if (!response.ok) throw new Error("网络请求失败");
    } catch (err) {
        console.error("标记失败，回滚状态", err);
        notifications = oldList;
        renderNotifications();
        alert("操作失败，请检查网络");
    }
}

// 可能会产生推送风暴, 后期需要采取其他措施
// ==========================================
// 1. 触发模态框 (绑定到通知栏的“双勾”按钮)
// ==========================================
window.triggerMarkAllRead = function () {
    // 如果没有通知，直接不理会，或者给个轻提示
    if (!notifications || notifications.length === 0) {
        // 可选：这里可以用你的 Toast 组件提示 "暂无未读消息"
        return;
    }

    const modal = document.getElementById('cs-confirm-modal');
    const content = document.getElementById('cs-confirm-content');

    // 显示模态框
    modal.classList.remove('hidden');
    modal.classList.add('flex'); // 使用 flex 居中

    // 简单的入场动画 (配合 Tailwind 的 transition 类)
    // 稍微延迟一下让 display:flex 生效后再加 opacity，触发 CSS transition
    setTimeout(() => {
        content.classList.remove('scale-95', 'opacity-0');
        content.classList.add('scale-100', 'opacity-100');
    }, 10);
}

// ==========================================
// 2. 关闭模态框 (绑定到模态框的“取消”按钮)
// ==========================================
window.hideConfirmModal = function () {
    const modal = document.getElementById('cs-confirm-modal');
    const content = document.getElementById('cs-confirm-content');

    // 退场动画
    content.classList.remove('scale-100', 'opacity-100');
    content.classList.add('scale-95', 'opacity-0');

    // 等待动画结束后隐藏 DOM
    setTimeout(() => {
        modal.classList.add('hidden');
        modal.classList.remove('flex');
    }, 200); // 这里的 200ms 要和你 CSS 中的 duration 对应
}

// ==========================================
// 3. 执行全部已读 (绑定到模态框的“确认清空”按钮)
// ==========================================
window.confirmMarkAllRead = async function () {
    // 1. 先关闭模态框
    hideConfirmModal();

    // 2. 备份旧数据 (用于出错回滚)
    const oldList = [...notifications];

    // 3. 提取需要发送给后端的 ID
    const unreadIds = oldList.map(n => n.id);

    // 4. 乐观 UI 更新：立刻清空界面，给用户极快的反馈
    notifications = [];
    renderNotifications(); // 这会自动隐藏红点和数字

    // 可选：关闭通知下拉列表，体验更好
    // const dropdown = document.getElementById('cs-notification-dropdown');
    // if(dropdown) dropdown.classList.add('hidden');

    try {
        const response = await fetch('/server/markReadBatch/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCookie('csrftoken')
            },
            body: JSON.stringify({ ids: unreadIds })
        });

        if (!response.ok) throw new Error("Batch update failed");

        // 成功了，什么都不用做，UI 已经是空的了

    } catch (err) {
        console.error("Mark all read failed:", err);

        // 5. 出错回滚：恢复数据和界面
        notifications = oldList;
        renderNotifications();

        // 提示用户 (建议用 Toast，这里先用 alert 兜底)
        alert("网络请求失败，操作已撤销");
    }
}

// ================== 3. 聊天窗口逻辑 ==================
const chatUsers = [
    {
        id: 1,
        name: "人力资源-张三",
        msg: "您好，关于您的简历...",
        time: "10:30",
        avatar: "/static/picture/user.png",
        active: false,
        unread: true
    },
    {
        id: 2,
        name: "技术面试官-李四",
        msg: "面试时间定在下周二",
        time: "昨天",
        avatar: "/static/picture/user.png",
        active: false,
        unread: false
    },
    {
        id: 3,
        name: "猎头顾问-王五",
        msg: "有个新机会...",
        time: "前天",
        avatar: "/static/picture/user.png",
        active: false,
        unread: false
    },
];

const chatWindow = document.getElementById('cs-chat-window');
const chatBadge = document.getElementById('cs-chat-badge');

function toggleChatWindow() {
    if (chatWindow.classList.contains('hidden')) {
        chatWindow.classList.remove('hidden');
        chatBadge.classList.add('hidden');
        setTimeout(() => {
            chatWindow.classList.remove('scale-95', 'opacity-0');
        }, 10);

        if (!chatUsers.some(u => u.active)) {
            selectChatUser(chatUsers[0].id);
        } else {
            renderChatUsers();
        }

    } else {
        chatWindow.classList.add('scale-95', 'opacity-0');
        setTimeout(() => {
            chatWindow.classList.add('hidden');
        }, 300);
    }
}

window.toggleChatWindow = toggleChatWindow;

function renderChatUsers() {
    const userList = document.getElementById('cs-chat-user-list');
    userList.innerHTML = '';

    chatUsers.forEach(user => {
        const div = document.createElement('div');
        div.className = `p-3 rounded-xl flex items-center gap-3 cursor-pointer hover:bg-white transition-colors ${user.active ? 'bg-white shadow-sm border border-slate-100' : ''}`;
        div.onclick = () => selectChatUser(user.id);
        div.innerHTML = `
                    <div class="relative shrink-0">
                        <img src="${user.avatar}" class="w-10 h-10 rounded-full object-cover border border-slate-100">
                        <span class="absolute bottom-0 right-0 w-2.5 h-2.5 bg-green-500 border-2 border-white rounded-full"></span>
                    </div>
                    <div class="flex-1 min-w-0">
                        <div class="flex items-center justify-between mb-0.5">
                            <h5 class="text-sm font-bold text-slate-800 truncate">${user.name}</h5>
                            <span class="text-[10px] text-slate-400">${user.time}</span>
                        </div>
                        <p class="text-xs text-slate-500 truncate font-medium">${user.msg}</p>
                    </div>
                    ${user.unread ? '<div class="w-2 h-2 rounded-full bg-red-500 shrink-0"></div>' : ''}
                `;
        userList.appendChild(div);
    });
}

function selectChatUser(id) {
    chatUsers.forEach(u => {
        if (u.id === id) {
            u.active = true;
            u.unread = false;
        } else u.active = false;
    });
    renderChatUsers();

    const user = chatUsers.find(u => u.id === id);
    document.getElementById('cs-chat-header-name').innerText = user.name;

    const msgContainer = document.getElementById('cs-chat-messages');
    msgContainer.innerHTML = `
                <div class="text-center text-xs text-slate-400 my-4">Today, ${user.time}</div>
                <div class="flex gap-3">
                    <img src="${user.avatar}" class="w-8 h-8 rounded-full self-end mb-1">
                    <div class="max-w-[70%] bg-white border border-slate-100 text-slate-700 px-4 py-2 rounded-2xl rounded-bl-none shadow-sm text-sm">
                        ${user.msg}
                    </div>
                </div>
                <div class="flex gap-3 flex-row-reverse">
                     <div class="w-8 h-8 rounded-full bg-brand-600 flex items-center justify-center text-white text-xs self-end mb-1">Me</div>
                     <div class="max-w-[70%] bg-brand-600 text-white px-4 py-2 rounded-2xl rounded-br-none shadow-sm text-sm">
                        好的，收到，谢谢！
                    </div>
                </div>
            `;
    msgContainer.scrollTop = msgContainer.scrollHeight;
}

document.getElementById('cs-chat-send-btn').addEventListener('click', function () {
    const input = document.getElementById('cs-chat-input');
    const msg = input.value.trim();
    if (!msg) return;

    const msgContainer = document.getElementById('cs-chat-messages');

    const myMsgHtml = `
                <div class="flex gap-3 flex-row-reverse animate-slide-up">
                     <div class="w-8 h-8 rounded-full bg-brand-600 flex items-center justify-center text-white text-xs self-end mb-1">Me</div>
                     <div class="max-w-[70%] bg-brand-600 text-white px-4 py-2 rounded-2xl rounded-br-none shadow-sm text-sm">
                        ${msg}
                    </div>
                </div>
            `;
    msgContainer.insertAdjacentHTML('beforeend', myMsgHtml);
    input.value = '';
    msgContainer.scrollTop = msgContainer.scrollHeight;
});

document.getElementById('cs-chat-emoji-btn').addEventListener('click', function () {
    alert('表情功能开发中...');
});
document.getElementById('cs-chat-attach-btn').addEventListener('click', function () {
    alert('附件上传功能开发中...');
});

// ================== 4. 初始化 ==================
document.addEventListener('DOMContentLoaded', function () {
    const notifBtn = document.getElementById('cs-notification-btn');
    const notifDropdown = document.getElementById('cs-notification-dropdown');
    const notifCloseBtn = document.getElementById('cs-notification-close');

    renderNotifications();

    if (notifBtn) {
        notifBtn.addEventListener('click', function (e) {
            e.stopPropagation();
            notifDropdown.classList.toggle('hidden');
        });
    }
    if (notifCloseBtn) {
        notifCloseBtn.addEventListener('click', function (e) {
            e.stopPropagation();
            notifDropdown.classList.add('hidden');
        });
    }
    document.addEventListener('click', function (e) {
        if (notifDropdown && !document.getElementById('cs-notification-wrapper').contains(e.target)) {
            notifDropdown.classList.add('hidden');
        }
    });

    const chatBtn = document.getElementById('cs-chat-btn');
    if (chatBtn) {
        chatBtn.addEventListener('click', function (e) {
            e.stopPropagation();
            toggleChatWindow();
        });
        const hasUnread = chatUsers.some(u => u.unread);
        if (hasUnread) {
            document.getElementById('cs-chat-badge').classList.remove('hidden');
        }
    }
});


