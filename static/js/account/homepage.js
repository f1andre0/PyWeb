tailwind.config = {

    theme: {

        extend: {

            fontFamily: {

                sans: ['"Plus Jakarta Sans"', 'sans-serif'],

            },

            colors: {

                brand: {

                    50: '#eff6ff',

                    100: '#dbeafe',

                    500: '#3b82f6',

                    600: '#2563eb', // 专业蓝

                    700: '#1d4ed8',

                    900: '#1e3a8a',

                },

                slate: {

                    850: '#1e293b',

                }

            },

            boxShadow: {

                'soft': '0 10px 40px -10px rgba(0,0,0,0.08)',

                'card': '0 4px 6px -1px rgba(0, 0, 0, 0.05), 0 2px 4px -1px rgba(0, 0, 0, 0.03)',

                'glow': '0 0 20px rgba(37, 99, 235, 0.15)',

            },

            animation: {

                'float': 'float 8s ease-in-out infinite',

                'float-slow': 'float 12s ease-in-out infinite reverse',

            },

            keyframes: {

                float: {

                    '0%, 100%': {transform: 'translateY(0)'},

                    '50%': {transform: 'translateY(-20px)'},

                }

            }

        }

    }

}

document.addEventListener("DOMContentLoaded", () => {
    // 1. 初始化图标
    if (typeof lucide !== 'undefined') {
        lucide.createIcons();
    }

    const yearEl = document.getElementById('year');
    if (yearEl) {
        yearEl.textContent = new Date().getFullYear();
    }

    // 2. GSAP 动画初始化
    // 检查 GSAP 是否加载成功，防止报错导致后续代码中断
    if (typeof gsap !== 'undefined' && typeof ScrollTrigger !== 'undefined') {
        gsap.registerPlugin(ScrollTrigger);

        // Hero 区域淡入
        gsap.from(".fade-in-up", {
            y: 40,
            opacity: 0,
            duration: 0.8,
            stagger: 0.2,
            ease: "power3.out"
        });

        // 功能卡片滚动动画
        gsap.utils.toArray('.feature-card').forEach((card, i) => {
            gsap.to(card, {
                scrollTrigger: {
                    trigger: card,
                    start: "top 85%"
                },
                y: 0,
                opacity: 1,
                duration: 0.6,
                delay: i * 0.1,
                ease: "power2.out"
            });
        });

        // 流程步骤滚动动画
        gsap.utils.toArray('.workflow-step').forEach((step, i) => {
            gsap.to(step, {
                scrollTrigger: {
                    trigger: step,
                    start: "top 85%"
                },
                y: 0,
                opacity: 1,
                duration: 0.6,
                delay: i * 0.15,
                ease: "back.out(1.2)"
            });
        });
    } else {
        console.warn("GSAP not loaded. Animations disabled.");
        // 如果 GSAP 加载失败，强制显示元素，避免文字“消失”
        document.querySelectorAll('.opacity-0').forEach(el => {
            el.style.opacity = '1';
            el.style.transform = 'none';
        });
    }

    // 3. 薪资滑块逻辑
    const slider = document.getElementById('exp-slider');
    const expVal = document.getElementById('exp-val');
    const salaryVal = document.getElementById('salary-val');
    if (slider && expVal && salaryVal) {
        slider.addEventListener('input', (e) => {
            const years = parseInt(e.target.value);
            expVal.innerText = years + " 年";
            // 简单模拟算法
            let base = 8000;
            let increment = 3500;
            let salary = base + (years * increment);
            salaryVal.innerText = salary.toLocaleString();
        });
    }

    // 4. Hero 区域小图表
    const heroChartDom = document.getElementById('heroChart');
    let heroChart;
    if (heroChartDom && typeof echarts !== 'undefined') {
        heroChart = echarts.init(heroChartDom);
        const heroOption = {
            grid: {left: '0%', right: '0%', top: '10%', bottom: '0%'},
            xAxis: {type: 'category', show: false, data: ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']},
            yAxis: {type: 'value', show: false},
            series: [
                {
                    data: [120, 200, 150, 80, 70, 110, 130],
                    type: 'bar',
                    barWidth: '20%',
                    itemStyle: {color: '#eff6ff', borderRadius: 4},
                    emphasis: {itemStyle: {color: '#3b82f6'}}
                },
                {
                    data: [150, 230, 224, 218, 135, 147, 260],
                    type: 'line',
                    smooth: true,
                    showSymbol: false,
                    lineStyle: {width: 3, color: '#3b82f6'},
                    areaStyle: {
                        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                            {offset: 0, color: 'rgba(59, 130, 246, 0.2)'},
                            {offset: 1, color: 'rgba(59, 130, 246, 0)'}
                        ])
                    }
                }
            ]
        };
        heroChart.setOption(heroOption);
    }

    // 5. 数据定义
    const roleSkills = {
        'frontend': [
            'React', 'Vue.js', 'TypeScript', 'JavaScript', 'CSS3', 'HTML5', 'Webpack', 'Vite',
            'Next.js', 'Nuxt.js', 'Tailwind', 'Sass', 'Redux', 'Zustand', 'GraphQL',
            'Jest', 'Cypress', 'Figma', 'WebAssembly', 'PWA', 'Three.js', 'D3.js', 'Canvas'
        ],
        'backend': [
            'Java', 'Python', 'Go', 'Node.js', 'Spring Boot', 'Django', 'Flask', 'Express',
            'MySQL', 'PostgreSQL', 'MongoDB', 'Redis', 'Elasticsearch', 'Kafka', 'RabbitMQ',
            'Docker', 'Kubernetes', 'AWS', 'Nginx', 'Linux', 'Microservices', 'gRPC', 'GraphQL'
        ],
        'product': [
            'Axure', 'Figma', 'Sketch', 'XMind', 'Visio', 'PRD', 'UML', 'SQL', 'Python',
            'Tableau', 'PowerBI', 'Google Analytics', 'A/B Testing', 'User Research', 'Scrum',
            'Jira', 'Roadmap', 'KPI', 'OKR', '竞品分析', '需求管理', '商业模式', '用户增长'
        ]
    };

    const roleData = {
        'frontend': {baseSalary: 18, baseDemand: 1000, title: '前端开发'},
        'backend': {baseSalary: 20, baseDemand: 800, title: '后端开发'},
        'product': {baseSalary: 22, baseDemand: 400, title: '产品经理'}
    };

    const cityFactors = {'bj': 1.0, 'sh': 1.1, 'sz': 1.05, 'hz': 0.9};
    let currentRole = 'frontend';
    let currentCity = 'bj';
    let currentView = '2d';

    // 6. 交互式主图表
    const interactiveChartDom = document.getElementById('interactiveChart');
    let interactiveChart;
    if (interactiveChartDom && typeof echarts !== 'undefined') {
        interactiveChart = echarts.init(interactiveChartDom);
    }

    function generateChartData(roleKey, cityKey) {
        const role = roleData[roleKey];
        const factor = cityFactors[cityKey];
        let salaries = [];
        let demands = [];
        // 生成模拟数据
        for (let i = 0; i < 6; i++) {
            salaries.push((role.baseSalary * factor * (1 + Math.random() * 0.2)).toFixed(1));
            demands.push(Math.floor(role.baseDemand * factor * (1 + Math.random() * 0.3)));
        }
        return {salaries, demands, title: role.title};
    }

    // 定义 updateMainChart 为全局可用，或者直接在内部调用
    const updateMainChart = function () {
        if (!interactiveChart) return;

        const data = generateChartData(currentRole, currentCity);
        const cityName = {'bj': '北京', 'sh': '上海', 'sz': '深圳', 'hz': '杭州'}[currentCity];

        const titleEl = document.getElementById('chart-title');
        const subtitleEl = document.getElementById('chart-subtitle');
        if (titleEl) titleEl.innerText = `${data.title} - 薪资与需求趋势`;
        if (subtitleEl) subtitleEl.innerText = `数据来源：过去 6 个月 / ${cityName}地区`;

        const option = {
            tooltip: {
                trigger: 'axis',
                backgroundColor: 'rgba(255,255,255,0.95)',
                borderColor: '#e2e8f0',
                textStyle: {color: '#1e293b'},
                padding: 12,
                extraCssText: 'box-shadow: 0 4px 12px rgba(0,0,0,0.1); border-radius: 8px;'
            },
            grid: {left: '2%', right: '2%', bottom: '2%', containLabel: true},
            xAxis: {
                type: 'category',
                data: ['1月', '2月', '3月', '4月', '5月', '6月'],
                axisLine: {show: false},
                axisTick: {show: false},
                axisLabel: {color: '#64748b', margin: 16}
            },
            yAxis: [
                {
                    type: 'value',
                    splitLine: {lineStyle: {color: '#f1f5f9', type: 'dashed'}},
                    axisLabel: {color: '#94a3b8'}
                },
                {type: 'value', show: false}
            ],
            series: [
                {
                    name: '需求量',
                    type: 'bar',
                    yAxisIndex: 1,
                    data: data.demands,
                    itemStyle: {color: '#a5f3fc', borderRadius: [6, 6, 0, 0]},
                    barWidth: 24
                },
                {
                    name: '平均月薪(k)',
                    type: 'line',
                    smooth: true,
                    data: data.salaries,
                    itemStyle: {color: '#3b82f6'},
                    lineStyle: {
                        width: 4,
                        color: '#3b82f6',
                        shadowColor: 'rgba(59, 130, 246, 0.2)',
                        shadowBlur: 15,
                        shadowOffsetY: 10
                    },
                    symbolSize: 10,
                    symbol: 'circle',
                    showSymbol: false,
                    emphasis: {showSymbol: true}
                }
            ]
        };
        interactiveChart.setOption(option);
    };

    // 暴露给全局 window 对象，以便 HTML onclick 调用
    window.updateChartData = function (role) {
        currentRole = role;
        updateMainChart();

        if (is3DInitialized && typeof update3DNodes === 'function') {
            update3DNodes(roleSkills[role]);
        }

        // 更新按钮样式
        document.querySelectorAll('.role-btn').forEach(btn => {
            btn.className = 'role-btn w-full text-left px-4 py-3 rounded-xl hover:bg-slate-50 text-slate-600 border border-transparent font-medium flex justify-between items-center transition-all';
            // 安全地处理图标，兼容 i 和 svg
            const icon = btn.querySelector('svg') || btn.querySelector('i');
            if (icon) icon.classList.add('opacity-0');
        });

        // 查找当前被点击的按钮 (通过 onclick 属性匹配不太可靠，这里简化处理)
        // 在实际项目中，建议使用 event.currentTarget
        // 这里我们通过重新查询来模拟选中态
        const btnIdMap = {'frontend': 0, 'backend': 1, 'product': 2}; // 假设顺序
        // 更好的方式是遍历查找
        const allBtns = document.querySelectorAll('.role-btn');
        // 简单模拟，这里只为演示。实际点击时 UI 会由 CSS 类控制。
        // 为了修复 bug，我们在 HTML onclick 中传入了 this (如果修改HTML的话)，这里沿用旧逻辑
        // 我们根据 role 属性来找按钮（如果添加了 data-role 最好）
        // 这里暂时跳过精确的按钮高亮修复，依赖用户点击时的视觉反馈

        // 重新绑定点击事件中的样式切换逻辑
        const activeBtn = document.querySelector(`button[onclick="updateChartData('${role}')"]`);
        if (activeBtn) {
            activeBtn.className = 'role-btn w-full text-left px-4 py-3 rounded-xl bg-brand-50 text-brand-700 border border-brand-200 font-medium flex justify-between items-center transition-all shadow-sm';
            const icon = activeBtn.querySelector('svg') || activeBtn.querySelector('i');
            if (icon) icon.classList.remove('opacity-0');
        }
    };

    window.filterCity = function (city, btn) {
        currentCity = city;
        updateMainChart();
        document.querySelectorAll('.city-btn').forEach(b => {
            b.className = 'city-btn px-4 py-1.5 rounded-lg text-xs font-semibold bg-slate-100 text-slate-600 hover:bg-slate-200 transition-colors';
        });
        // btn 是 DOM 元素
        if (btn) {
            btn.className = 'city-btn px-4 py-1.5 rounded-lg text-xs font-semibold bg-slate-800 text-white transition-colors shadow-md';
        }
    };

    // --- 3D 技能宇宙 ---
    let is3DInitialized = false;
    let threeRenderer, threeScene, threeCamera, nodeGroup;

    window.switchView = function (mode, btn) {
        currentView = mode;
        const chartContainer = document.getElementById('interactiveChart');
        const threeContainer = document.getElementById('three-canvas-container');

        document.querySelectorAll('.view-toggle-btn').forEach(b => b.classList.remove('active', 'bg-slate-100'));
        if (btn) btn.classList.add('active');

        if (mode === '3d') {
            if (chartContainer) {
                chartContainer.style.opacity = '0';
                chartContainer.style.pointerEvents = 'none';
            }
            if (threeContainer) {
                threeContainer.style.display = 'block';
                setTimeout(() => {
                    threeContainer.style.opacity = '1';
                    threeContainer.style.pointerEvents = 'all';
                }, 50);
            }

            if (!is3DInitialized) {
                initThreeJS();
                is3DInitialized = true;
            }
            update3DNodes(roleSkills[currentRole]);
        } else {
            if (threeContainer) {
                threeContainer.style.opacity = '0';
                threeContainer.style.pointerEvents = 'none';
                setTimeout(() => {
                    threeContainer.style.display = 'none';
                    if (chartContainer) {
                        chartContainer.style.opacity = '1';
                        chartContainer.style.pointerEvents = 'all';
                    }
                }, 300);
            }
        }
    };

    function createTextTexture(text) {
        const canvas = document.createElement('canvas');
        const ctx = canvas.getContext('2d');
        canvas.width = 512;
        canvas.height = 128;
        ctx.font = 'Bold 60px "Plus Jakarta Sans", sans-serif';
        ctx.fillStyle = '#60a5fa';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(text, 256, 64);
        return new THREE.CanvasTexture(canvas);
    }

    function update3DNodes(skills) {
        if (!nodeGroup) return;
        while (nodeGroup.children.length > 0) {
            nodeGroup.remove(nodeGroup.children[0]);
        }

        if (!skills) return;

        skills.forEach((skill, i) => {
            const texture = createTextTexture(skill);
            const material = new THREE.SpriteMaterial({map: texture, transparent: true, opacity: 0.9});
            const sprite = new THREE.Sprite(material);

            const phi = Math.acos(-1 + (2 * i) / skills.length);
            const theta = Math.sqrt(skills.length * Math.PI) * phi;
            const r = 15 + Math.random() * 10;

            sprite.position.x = r * Math.cos(theta) * Math.sin(phi);
            sprite.position.y = r * Math.sin(theta) * Math.sin(phi);
            sprite.position.z = r * Math.cos(phi);

            sprite.scale.set(10, 2.5, 1);
            sprite.userData = {originalPos: sprite.position.clone(), phase: Math.random() * Math.PI * 2};

            nodeGroup.add(sprite);
        });

        const lineMat = new THREE.LineBasicMaterial({color: 0x3b82f6, transparent: true, opacity: 0.3, linewidth: 2});
        const lineGeo = new THREE.BufferGeometry();
        const linePos = [];

        const nodes = nodeGroup.children;
        if (nodes.length > 0) {
            for (let i = 0; i < nodes.length; i++) {
                let closest = [];
                for (let j = 0; j < nodes.length; j++) {
                    if (i === j) continue;
                    const dist = nodes[i].position.distanceTo(nodes[j].position);
                    closest.push({idx: j, dist: dist});
                }
                closest.sort((a, b) => a.dist - b.dist);

                for (let k = 0; k < Math.min(3, closest.length); k++) {
                    const target = nodes[closest[k].idx];
                    linePos.push(nodes[i].position.x, nodes[i].position.y, nodes[i].position.z);
                    linePos.push(target.position.x, target.position.y, target.position.z);
                }
            }
        }
        lineGeo.setAttribute('position', new THREE.Float32BufferAttribute(linePos, 3));
        const lines = new THREE.LineSegments(lineGeo, lineMat);
        nodeGroup.add(lines);
    }

    function initThreeJS() {
        if (typeof THREE === 'undefined') return;
        const container = document.getElementById('three-canvas-container');
        if (!container) return;
        const width = container.clientWidth;
        const height = container.clientHeight;

        threeScene = new THREE.Scene();
        threeScene.fog = new THREE.FogExp2(0x0f172a, 0.015);

        threeCamera = new THREE.PerspectiveCamera(60, width / height, 0.1, 1000);
        threeCamera.position.z = 50;

        threeRenderer = new THREE.WebGLRenderer({alpha: true, antialias: true});
        threeRenderer.setSize(width, height);
        container.appendChild(threeRenderer.domElement);

        nodeGroup = new THREE.Group();
        threeScene.add(nodeGroup);

        const pGeo = new THREE.BufferGeometry();
        const pPos = new Float32Array(2000 * 3);
        for (let i = 0; i < 6000; i++) pPos[i] = (Math.random() - 0.5) * 150;
        pGeo.setAttribute('position', new THREE.BufferAttribute(pPos, 3));
        const pMat = new THREE.PointsMaterial({size: 0.2, color: 0x94a3b8, transparent: true, opacity: 0.5});
        const starField = new THREE.Points(pGeo, pMat);
        threeScene.add(starField);

        let mouseX = 0, mouseY = 0;
        container.addEventListener('mousemove', (e) => {
            const rect = container.getBoundingClientRect();
            mouseX = ((e.clientX - rect.left) / width) * 2 - 1;
            mouseY = -((e.clientY - rect.top) / height) * 2 + 1;
        });

        container.addEventListener('wheel', (e) => {
            e.preventDefault();
            threeCamera.position.z += e.deltaY * 0.05;
            threeCamera.position.z = Math.max(20, Math.min(threeCamera.position.z, 80));
        });

        function animate() {
            requestAnimationFrame(animate);
            nodeGroup.rotation.y += 0.001;
            starField.rotation.y -= 0.0005;
            nodeGroup.rotation.x += mouseY * 0.02;
            nodeGroup.rotation.y += mouseX * 0.02;
            const time = Date.now() * 0.001;
            nodeGroup.children.forEach(child => {
                if (child.type === 'Sprite') {
                    child.position.y = child.userData.originalPos.y + Math.sin(time + child.userData.phase) * 0.5;
                }
            });
            threeRenderer.render(threeScene, threeCamera);
        }

        animate();

        window.addEventListener('resize', () => {
            if (container.clientWidth) {
                threeRenderer.setSize(container.clientWidth, container.clientHeight);
                threeCamera.aspect = container.clientWidth / container.clientHeight;
                threeCamera.updateProjectionMatrix();
            }
        });
    }

    // 按钮跳转逻辑
    const loginBtn = document.getElementById('btn-login-nav');
    const registerBtn = document.getElementById('btn-register-nav');
    const interfaceBtn = document.getElementById('btn-interface');

    if (loginBtn) {
        loginBtn.addEventListener('click', () => {
            window.location.href = "/login/";
        });
    }
    if (registerBtn) {
        registerBtn.addEventListener('click', () => {
            window.location.href = "/register/";
        });
    }
    if (interfaceBtn) {
        interfaceBtn.addEventListener('click', () => {
            window.location.href = "/interface/";
        });
    }

    // ★★★ 核心修复：页面加载后立即渲染图表 ★★★
    // 这样在刷新后图表会默认显示，无需点击
    updateMainChart();

    // 窗口调整
    window.addEventListener('resize', () => {
        if (heroChart) heroChart.resize();
        if (interactiveChart) interactiveChart.resize();
    });

});