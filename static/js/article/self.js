document.addEventListener("DOMContentLoaded", function() {
    document.querySelectorAll(".highlight").forEach(function(block) {
        // 容错检查：如果没有 pre 标签则跳过
        const pre = block.querySelector("pre");
        if (!pre) return;

        // 1. 创建【外层壳】 (code-wrapper)：负责定位按钮
        const codeWrapper = document.createElement("div");
        codeWrapper.className = "code-wrapper";

        // 2. 创建【滚动层】 (highlight-container)：负责 overflow: auto
        const scrollBox = document.createElement("div");
        scrollBox.className = "highlight-container";

        // 3. 组装 DOM 结构
        // 原位置插入外壳
        block.parentNode.insertBefore(codeWrapper, block);
        // 外壳 包裹 滚动层
        codeWrapper.appendChild(scrollBox);
        // 滚动层 包裹 代码块
        scrollBox.appendChild(block);

        // 4. 创建复制按钮
        const btn = document.createElement("button");
        btn.className = "copy-btn";
        btn.innerText = "复制";

        // ★★★ 关键点：按钮必须添加给【外层壳】，这样才不会随滚动条移动 ★★★
        codeWrapper.appendChild(btn);

        // 5. 复制逻辑
        btn.addEventListener("click", function() {
            // 获取纯净代码逻辑：移除行号 span
            const lines = pre.innerHTML.split("\n");
            let code = "";
            lines.forEach(line => {
                // 处理空行
                if (line.trim() === "") { 
                    code += "\n"; 
                    return; 
                }
                
                // 创建临时元素解析 HTML
                const temp = document.createElement("div");
                temp.innerHTML = line;
                
                // 移除所有作为行号的 span (没有 class 的 span)
                temp.querySelectorAll("span").forEach(span => {
                    if (!span.className) span.remove();
                });
                
                code += temp.innerText + "\n";
            });
            
            // 移除末尾多余换行
            code = code.replace(/\n$/, "");

            // 执行剪贴板写入
            navigator.clipboard.writeText(code).then(() => {
                const originalText = btn.innerText;
                btn.innerText = "已复制！";
                btn.classList.add("copied");
                
                setTimeout(() => {
                    btn.innerText = originalText;
                    btn.classList.remove("copied");
                }, 1600);
            }).catch(err => {
                console.error("复制失败: ", err);
                btn.innerText = "失败";
            });
        });
    });
});

// 假设这是你的输入事件监听器内部
const input = document.getElementById('sidebar-search-input');
const suggestionsList = document.getElementById('search-suggestions');

input.addEventListener('input', function(e) {
    const query = e.target.value.trim();

    if (query.length < 1) {
        suggestionsList.style.display = 'none';
        return;
    }

    // 发起请求 (你原本的代码)
    fetch(`/esuggest/?q=${encodeURIComponent(query)}`)
        .then(response => response.json())
        .then(data => {
            // 1. 清空旧列表
            suggestionsList.innerHTML = '';

            // 2. 检查是否有数据
            if (data.suggestions && data.suggestions.length > 0) {
                // 去重（你的日志显示返回了5个重复的 Python，前端也可以做一次去重）
                const uniqueSuggestions = [...new Set(data.suggestions)];

                uniqueSuggestions.forEach(item => {
                    const li = document.createElement('li');
                    li.textContent = item; // 如果后端返回的是对象，这里可能是 item.value

                    // 点击建议项：填充输入框并提交（或者直接跳转）
                    li.addEventListener('click', function() {
                        input.value = item;
                        suggestionsList.style.display = 'none';
                        document.getElementById('searchform').submit(); // 自动提交搜索
                    });

                    suggestionsList.appendChild(li);
                });

                // 3. 关键：显示列表
                suggestionsList.style.display = 'block';
            } else {
                suggestionsList.style.display = 'none';
            }
        })
        .catch(error => {
            console.error('Error:', error);
            suggestionsList.style.display = 'none';
        });
});

document.addEventListener('DOMContentLoaded', function() {
    const searchInput = document.getElementById('sidebar-search-input');
    const suggestions = document.getElementById('search-suggestions');

    // 安全检查：如果页面上没有搜索框，就不运行
    if (!searchInput || !suggestions) return;

    // 1. 【关键步骤】传送门策略
    // 将下拉框从侧边栏（.widget）里移出来，直接挂载到 body 上。
    // 这样它就彻底摆脱了侧边栏 overflow: hidden/auto 的限制，再也不会被切掉或导致无法滚动了。
    document.body.appendChild(suggestions);

    // 2. 定位核心函数
    function positionDropdown() {
        // 性能优化：如果下拉框是隐藏的，就不浪费算力去计算位置
        if (suggestions.style.display === 'none') return;

        // 获取搜索输入框在当前视口中的精确位置
        const rect = searchInput.getBoundingClientRect();

        // 获取页面当前的滚动距离（兼容旧版浏览器）
        const scrollTop = window.pageYOffset || document.documentElement.scrollTop;
        const scrollLeft = window.pageXOffset || document.documentElement.scrollLeft;

        // 【强制样式覆盖】
        // 因为移到了 body 下，CSS 里的 width: 100% 会变成全屏宽，所以这里必须用 JS 强制指定宽度

        suggestions.style.position = 'absolute';
        suggestions.style.zIndex = '9999999'; // 确保在最顶层

        // 宽度 = 输入框的宽度
        suggestions.style.width = rect.width + 'px';

        // 垂直位置 = 输入框底部 + 页面滚动高度 + 8px (呼应 CSS 里的设计，留出悬浮间隙)
        suggestions.style.top = (rect.bottom + scrollTop + 8) + 'px';

        // 水平位置 = 输入框左侧 + 页面滚动距离
        suggestions.style.left = (rect.left + scrollLeft) + 'px';
    }

    // 3. 监听显示状态变化 (MutationObserver)
    // 当你的 fetch 逻辑把 display 改为 'block' 时，这个监听器会立即触发，重新计算位置
    const observer = new MutationObserver((mutations) => {
        mutations.forEach((mutation) => {
            if (mutation.type === 'attributes' && mutation.attributeName === 'style') {
                if (suggestions.style.display !== 'none') {
                    positionDropdown();
                }
            }
        });
    });

    // 开始监听 style 属性的变化
    observer.observe(suggestions, { attributes: true });

    // 4. 监听环境变化
    // 页面调整大小 (resize) 或 滚动 (scroll) 时，下拉框需要跟着输入框跑
    // useCapture: true 确保即使是侧边栏内部的滚动也能被捕获到
    window.addEventListener('resize', positionDropdown);
    window.addEventListener('scroll', positionDropdown, { capture: true, passive: true });

    // 5. 初始化尝试定位一次
    positionDropdown();
});


function do_reply(parentid) {
    // 1. 设置父评论 ID
    $("#id_parent_comment_id").val(parentid);

    // 2. 将评论表单移动到当前评论下方
    // 注意：在 Tailwind 的 flex 布局中，为了让表单显示在内容下方而不是右侧，
    // 我们最好将其追加到右侧内容容器(.flex-grow)的末尾，而不是外层容器(#div-comment-xx)
    // 但为了兼容性，我们先尝试追加到 #div-comment-xx，如果布局乱了，
    // 你可能需要修改这里为: $("#div-comment-" + parentid).find('.flex-grow').append($("#commentform"));
    $("#commentform").appendTo($("#div-comment-" + parentid));

    // 3. 隐藏“发表评论”标题，显示“取消回复”按钮
    $("#reply-title").hide();
    $("#cancel_comment").show();
}

function cancel_reply() {
    // 1. 恢复标题显示，隐藏取消按钮
    $("#reply-title").show();
    $("#cancel_comment").hide();

    // 2. 清空父评论 ID
    $("#id_parent_comment_id").val('');

    // 3. 将表单搬回原来的位置 (#respond 容器)
    $("#commentform").appendTo($("#respond"));
}


