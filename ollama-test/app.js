// Dynamic Futuristic Site Logic

// Default fallback data (matches Python script)
const DEFAULT_CONTENT = {
    brandName: "AETHERIS NEURAL",
    tagline: "인류의 한계를 넘어, 은하계 수준의 기술을 설계합니다",
    heroDescription: "에테리스 뉴럴은 양자 연산, 인공 중력 제어, 그리고 초공간 신경망 링크 기술을 융합하여 인류가 은하계 문명으로 도약할 수 있도록 이끕니다. 지금 바로 신경 연결을 활성화하고 미래를 설계하십시오.",
    features: [
        {
            title: "양자 의식 합성기",
            description: "다차원 양자 컴퓨터를 이용해 인간의 신경망을 인공 신경 매트릭스와 실시간으로 연결하고 사고의 대역폭을 극대화합니다.",
            icon: "cpu"
        },
        {
            title: "항중력 보존장 실드",
            description: "물리적 시공간 왜곡을 제어하여 임의의 반중력 영역을 설계하고, 외부 충격과 중력파로부터 우주선 및 기지를 완벽히 보호합니다.",
            icon: "shield"
        },
        {
            title: "초공간 분산 데이터 노드",
            description: "웜홀 데이터 빔을 활용하여 빛의 속도를 넘어서는 실시간 은하 전역 통신망 및 탈중앙화 정보 보존 인프라를 구축합니다.",
            icon: "database"
        }
    ],
    terminalWelcome: "[SYS_LOAD] Aetheris Core v8.9.2-ALPHA ... 연결 성공. 중력 제어 장치 대기 중. 신경 링크 상태 안정."
};

// SVG Icon dictionary
const SVG_ICONS = {
    cpu: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="4" width="16" height="16" rx="2" ry="2"></rect><rect x="9" y="9" width="6" height="6"></rect><line x1="9" y1="1" x2="9" y2="4"></line><line x1="15" y1="1" x2="15" y2="4"></line><line x1="9" y1="20" x2="9" y2="23"></line><line x1="15" y1="20" x2="15" y2="23"></line><line x1="20" y1="9" x2="23" y2="9"></line><line x1="20" y1="15" x2="23" y2="15"></line><line x1="1" y1="9" x2="4" y2="9"></line><line x1="1" y1="15" x2="4" y2="15"></line></svg>`,
    activity: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"></polyline></svg>`,
    globe: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"></circle><line x1="2" y1="12" x2="22" y2="12"></line><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"></path></svg>`,
    shield: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"></path></svg>`,
    database: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><ellipse cx="12" cy="5" rx="9" ry="3"></ellipse><path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"></path><path d="M3 12c0 1.66 4 3 9 3s9-1.34 9-3"></path></svg>`
};

let siteData = DEFAULT_CONTENT;

// 1. Fetch JSON Content
document.addEventListener("DOMContentLoaded", () => {
    fetch('content.json')
        .then(response => {
            if (!response.ok) throw new Error("File not found");
            return response.json();
        })
        .then(data => {
            siteData = data;
            initializeUI();
        })
        .catch(err => {
            console.warn("Could not load content.json. Using fallback default data.", err);
            siteData = DEFAULT_CONTENT;
            initializeUI();
        });
        
    initParticles();
    initTerminal();
});

// 2. Initialize UI with Data
function initializeUI() {
    // Nav Brand & Hero Title
    document.getElementById("nav-brand-name").innerText = siteData.brandName.toUpperCase();
    
    const heroTitleEl = document.getElementById("hero-title");
    heroTitleEl.innerText = siteData.brandName;
    heroTitleEl.setAttribute("data-text", siteData.brandName.toUpperCase());
    
    // Tagline & Description
    document.getElementById("hero-tagline").innerText = siteData.tagline;
    document.getElementById("hero-desc").innerText = siteData.heroDescription;
    
    // Terminal title prefix
    document.getElementById("terminal-title").innerText = `${siteData.brandName.toUpperCase()} // QUANTUM TERMINAL`;
    
    // Features Grid Rendering
    const grid = document.getElementById("features-grid");
    grid.innerHTML = ""; // Clear loader
    
    siteData.features.forEach((feature, idx) => {
        const card = document.createElement("div");
        card.className = "feature-card";
        
        const iconSvg = SVG_ICONS[feature.icon] || SVG_ICONS['cpu'];
        
        card.innerHTML = `
            <div class="card-icon-wrapper">
                ${iconSvg}
            </div>
            <h4 class="card-title">${feature.title}</h4>
            <p class="card-desc">${feature.description}</p>
        `;
        
        // Spotlight hover effect
        card.addEventListener("mousemove", (e) => {
            const rect = card.getBoundingClientRect();
            const x = e.clientX - rect.left;
            const y = e.clientY - rect.top;
            card.style.setProperty("--mouse-x", `${x}px`);
            card.style.setProperty("--mouse-y", `${y}px`);
        });
        
        grid.appendChild(card);
    });
    
    // Trigger terminal log init
    appendTerminalLine(siteData.terminalWelcome, "sys");
}

// 3. HTML5 Canvas Particles Network
let canvas, ctx;
let particles = [];

function initParticles() {
    canvas = document.getElementById("particle-canvas");
    ctx = canvas.getContext("2d");
    
    resizeCanvas();
    window.addEventListener("resize", resizeCanvas);
    
    // Create particles
    const particleCount = Math.min(window.innerWidth / 15, 80);
    particles = [];
    for (let i = 0; i < particleCount; i++) {
        particles.push(new Particle());
    }
    
    animateParticles();
}

function resizeCanvas() {
    canvas.width = window.innerWidth;
    canvas.height = window.innerHeight;
}

class Particle {
    constructor() {
        this.x = Math.random() * canvas.width;
        this.y = Math.random() * canvas.height;
        this.vx = (Math.random() - 0.5) * 0.4;
        this.vy = (Math.random() - 0.5) * 0.4;
        this.radius = Math.random() * 2 + 1;
        this.color = Math.random() > 0.4 ? "rgba(0, 240, 255, 0.4)" : "rgba(112, 0, 255, 0.35)";
    }
    
    update() {
        this.x += this.vx;
        this.y += this.vy;
        
        if (this.x < 0 || this.x > canvas.width) this.vx = -this.vx;
        if (this.y < 0 || this.y > canvas.height) this.vy = -this.vy;
    }
    
    draw() {
        ctx.beginPath();
        ctx.arc(this.x, this.y, this.radius, 0, Math.PI * 2);
        ctx.fillStyle = this.color;
        ctx.fill();
    }
}

function animateParticles() {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    
    // Render particle lines network
    for (let i = 0; i < particles.length; i++) {
        particles[i].update();
        particles[i].draw();
        
        for (let j = i + 1; j < particles.length; j++) {
            const dx = particles[i].x - particles[j].x;
            const dy = particles[i].y - particles[j].y;
            const dist = Math.sqrt(dx * dx + dy * dy);
            
            if (dist < 150) {
                ctx.beginPath();
                ctx.moveTo(particles[i].x, particles[i].y);
                ctx.lineTo(particles[j].x, particles[j].y);
                ctx.strokeStyle = `rgba(0, 240, 255, ${0.12 * (1 - dist / 150)})`;
                ctx.lineWidth = 1;
                ctx.stroke();
            }
        }
    }
    
    requestAnimationFrame(animateParticles);
}

// 4. Interactive Command Console Terminal
const terminalOutput = document.getElementById("terminal-output");
const terminalInput = document.getElementById("terminal-input");

function initTerminal() {
    terminalInput.addEventListener("keydown", (e) => {
        if (e.key === "Enter") {
            const inputVal = terminalInput.value.trim();
            if (inputVal) {
                processCommand(inputVal);
            }
            terminalInput.value = "";
        }
    });
}

function appendTerminalLine(text, className = "") {
    const line = document.createElement("div");
    line.className = `terminal-line ${className}`;
    line.innerText = text;
    terminalOutput.appendChild(line);
    
    const body = document.getElementById("terminal-body");
    body.scrollTop = body.scrollHeight;
}

function processCommand(rawCmd) {
    appendTerminalLine(`> ${rawCmd}`, "user");
    
    const cmd = rawCmd.toLowerCase();
    
    // Unlocking secret innovation modules
    if (cmd === "혁신 모듈 접근" || cmd === "innovation module access") {
        appendTerminalLine("==================================================", "sys");
        appendTerminalLine("[DECRYPTING] 보안 인가 해제 중...", "warning");
        setTimeout(() => {
            appendTerminalLine("[SUCCESS] 암호 키 해독 완료. 코어 모듈이 활성화되었습니다.", "success");
            appendTerminalLine("신경 커패시터 강도: 100%. 차원 안정기 활성상태.", "success");
            triggerSecretEffect();
        }, 1200);
        return;
    }
    
    switch (cmd) {
        case "help":
        case "?":
            appendTerminalLine("사용 가능한 명령 목록:");
            appendTerminalLine("  help, ?      : 도움말 출력");
            appendTerminalLine("  status       : 시스템 보안/출력 상태 분석");
            appendTerminalLine("  about        : 코퍼레이션 정보 요약");
            appendTerminalLine("  features     : 핵심 혁신 기술 리스팅");
            appendTerminalLine("  hack         : 신경망 암호 해킹 시뮬레이션");
            appendTerminalLine("  clear        : 터미널 로그 화면 초기화");
            break;
            
        case "status":
            appendTerminalLine("=== SYSTEM STATUS REPORT ===");
            appendTerminalLine("  [CORE NETWORK]      ONLINE (SSID: NEURAL-AETHER)");
            appendTerminalLine("  [LOCAL AI ENGINE]  ONLINE (Model: gemma4:e2b)");
            appendTerminalLine("  [QUANTUM SHIELD]   ACTIVE (100% Capacitance)");
            appendTerminalLine("  [GRAVITY ENGINE]   STABLE (Curvature: -1.04g)");
            appendTerminalLine("  [SECURITY ACCESS]   OMNI-CLEARANCE (Authorized)");
            break;
            
        case "about":
            appendTerminalLine(`브랜드명: ${siteData.brandName}`);
            appendTerminalLine(`슬로건: ${siteData.tagline}`);
            appendTerminalLine(`설명: ${siteData.heroDescription}`);
            break;
            
        case "features":
            appendTerminalLine("=== CORE TECHNOLOGIES ===");
            siteData.features.forEach((f, i) => {
                appendTerminalLine(`  [${i+1}] ${f.title}`);
                appendTerminalLine(`      ㄴ ${f.description}`);
            });
            break;
            
        case "hack":
            appendTerminalLine("[CRITICAL] 인가되지 않은 신경망 우회 탐지...", "warning");
            let count = 0;
            const lines = [
                "0x7FFF0010: INJECTING PARASITIC CODE MATRIX",
                "0x7FFF0044: BYPASSING GATEWAY FIREWALLS [OK]",
                "0x7FFF0088: DUMPING SECTOR MEMORY CHUNKS...",
                "ACCESS DENIED: RETRYING WITH QUANTUM COLLIDER",
                "OVERRIDING CHIP INTERPOLATOR...",
                "SYSTEM UNLOCKED. BROADCASTING NEURAL WAVES..."
            ];
            
            const hackInterval = setInterval(() => {
                if (count < lines.length) {
                    appendTerminalLine(`  ${lines[count]}`, count === 3 ? "warning" : "sys");
                    count++;
                } else {
                    clearInterval(hackInterval);
                    appendTerminalLine(">>> [SUCCESS] HACK COMPLETED. CORE DECRYPTED.", "success");
                    triggerSecretEffect();
                }
            }, 500);
            break;
            
        case "clear":
            terminalOutput.innerHTML = "";
            break;
            
        default:
            appendTerminalLine(`오류: 알 수 없는 명령어 '${rawCmd}'. 도움말은 'help'를 입력하십시오.`, "warning");
    }
}

// Visual triggers when secret unlocked
function triggerSecretEffect() {
    const core = document.querySelector(".orb-core");
    if (core) {
        core.style.background = "radial-gradient(circle, #ffffff 0%, var(--neon-magenta) 60%, var(--neon-purple) 100%)";
        core.style.boxShadow = "var(--glow-magenta), 0 0 60px var(--neon-magenta)";
        
        setTimeout(() => {
            core.style.background = "radial-gradient(circle, #ffffff 0%, var(--neon-cyan) 60%, var(--neon-purple) 100%)";
            core.style.boxShadow = "var(--glow-cyan), 0 0 40px var(--neon-purple)";
        }, 5000);
    }
    
    // Add flashing visual to status indicator
    const dot = document.querySelector(".status-dot");
    const text = document.querySelector(".status-text");
    if (dot && text) {
        dot.style.backgroundColor = "var(--neon-magenta)";
        dot.style.boxShadow = "var(--glow-magenta)";
        text.innerText = "OVERLOAD MATRIX ACTIVE";
        text.style.color = "var(--neon-magenta)";
        
        setTimeout(() => {
            dot.style.backgroundColor = "var(--neon-cyan)";
            dot.style.boxShadow = "var(--glow-cyan)";
            text.innerText = "NEURAL LINK ACTIVE";
            text.style.color = "var(--neon-cyan)";
        }, 5000);
    }
}

// Helpers
function scrollToTerminal() {
    const el = document.getElementById("terminal-section");
    if (el) {
        el.scrollIntoView({ behavior: "smooth" });
        setTimeout(() => {
            terminalInput.focus();
        }, 600);
    }
}

// Navigation active toggle on scroll
window.addEventListener("scroll", () => {
    const sections = ["hero", "features", "terminal-section"];
    const scrollPos = window.scrollY + 100;
    
    sections.forEach(id => {
        const el = document.getElementById(id);
        if (el) {
            const top = el.offsetTop;
            const height = el.offsetHeight;
            
            if (scrollPos >= top && scrollPos < top + height) {
                document.querySelectorAll(".nav-link").forEach(link => {
                    link.classList.remove("active");
                    const targetHref = id === "terminal-section" ? "#terminal-section" : `#${id}`;
                    if (link.getAttribute("href") === targetHref) {
                        link.classList.add("active");
                    }
                });
            }
        }
    });
});
