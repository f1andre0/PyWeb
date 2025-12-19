(function() {
    'use strict';

    // 配置项
    const CONFIG = {
        containerSelector: '.article-recommendations', // 外层容器类名
        cardSelector: '.animate-fade-up', // 每一个卡片项（对应HTML中的动画类）
        linkSelector: 'a.group', // 实际的点击链接
    };

    document.addEventListener('DOMContentLoaded', function() {
        initRecommendations();
    });

    function initRecommendations() {
        const container = document.querySelector(CONFIG.containerSelector);

        if (!container) {
            // 如果页面没有推荐模块，直接退出，节省性能
            return;
        }

        // 1. 初始化点击统计
        trackRecommendationClicks(container);

        // 2. 初始化滚动入场动画 (Scroll Reveal)
        initScrollReveal(container);
    }

    function trackRecommendationClicks(container) {
        const links = container.querySelectorAll(CONFIG.linkSelector);

        links.forEach(function(link) {
            link.addEventListener('click', function(e) {
                // 优先获取 title 属性，如果没有则获取内部文本
                const articleTitle = this.getAttribute('title') || this.innerText.trim();
                const articleUrl = this.href;

                // Google Analytics (GA4) / GTag 支持
                if (typeof gtag !== 'undefined') {
                    gtag('event', 'recommendation_click', {
                        'event_category': 'engagement',
                        'event_label': articleTitle,
                        'link_url': articleUrl
                    });
                }

                // 调试日志 (开发模式下查看)
                // console.log('Recommendation Clicked:', { title: articleTitle, url: articleUrl });
            });
        });
    }
    function initScrollReveal(container) {
        const cards = container.querySelectorAll(CONFIG.cardSelector);

        if (cards.length === 0) return;

        // IntersectionObserver 配置
        const observerOptions = {
            root: null, // 视口
            rootMargin: '0px',
            threshold: 0.1 // 只要露出 10% 就触发
        };

        const observer = new IntersectionObserver(function(entries, obs) {
            entries.forEach(function(entry) {
                if (entry.isIntersecting) {
                    const card = entry.target;

                    // 核心逻辑：
                    // 这里的动画是通过 CSS animation-play-state 控制，或者通过添加类名触发
                    // 简单的做法：我们利用 HTML 里已经写好的 animation-delay
                    // 只要元素进入视口，我们就确保它处于 "running" 状态

                    // 移除 'paused' 状态 (如果我们在 CSS 里默认暂停了它)
                    // 或者，如果你没有修改 CSS，这里其实只是作为一个加载钩子

                    // 增强版逻辑：手动添加一个激活类，确保用户看到时才动
                    card.style.animationPlayState = 'running';

                    // 停止观察该元素 (动画只播放一次)
                    obs.unobserve(card);
                }
            });
        }, observerOptions);

        cards.forEach(function(card) {
            // 1. 初始状态：强制暂停动画，防止页面加载时底部的卡片已经偷偷播放完了
            card.style.animationPlayState = 'paused';
            // 2. 开始观察
            observer.observe(card);
        });
    }

    // 暴露接口 (可选，用于调试)
    window.ArticleRecommendation = {
        init: initRecommendations
    };

})();