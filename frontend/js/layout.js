// =========================================================================
// SMARTBIZ PRO - ADAPTIVE MULTI-PAGE SHELL & SECTOR ENGINE
// =========================================================================

const SECTOR_CONFIG = {
    "Pharmacy": {
        icon: "💊",
        badge: "PHARMACY PRO",
        invLabel: "Dawa & Stoki (Dispensary)",
        posLabel: "Kaunta ya Mauzo (POS)",
        itemNoun: "Dawa / Bidhaa",
        showExpiry: true
    },
    "Retail & Grocery": {
        icon: "🛒",
        badge: "RETAIL PRO",
        invLabel: "Inventory / Stoo",
        posLabel: "Point of Sale (POS)",
        itemNoun: "Bidhaa",
        showExpiry: true
    },
    "Hardware": {
        icon: "🛠️",
        badge: "HARDWARE PRO",
        invLabel: "Vifaa vya Ujenzi",
        posLabel: "Mauzo (POS)",
        itemNoun: "Kifaa",
        showExpiry: false
    },
    "Electronics": {
        icon: "📱",
        badge: "TECH PRO",
        invLabel: "Vifaa & Serial/Batch",
        posLabel: "Mauzo (POS)",
        itemNoun: "Kifaa",
        showExpiry: false
    },
    "Others": {
        icon: "🏢",
        badge: "BUSINESS PRO",
        invLabel: "Inventory / Bidhaa",
        posLabel: "Point of Sale (POS)",
        itemNoun: "Bidhaa",
        showExpiry: false
    }
};

function getCurrentSectorConfig() {
    const bType = localStorage.getItem("smartbiz_business_type") || "Retail & Grocery";
    return SECTOR_CONFIG[bType] || SECTOR_CONFIG["Others"];
}

function initMultiPageLayout(activePage, pageTitle, pageSubtitle) {
    const token = localStorage.getItem("smartbiz_token") || sessionStorage.getItem("smartbiz_token");
    if (!token) {
        window.location.href = "index.html";
        return;
    }

    const username = localStorage.getItem("smartbiz_username") || "Mkurugenzi";
    const role = localStorage.getItem("smartbiz_user_role") || "Administrator";
    const businessType = localStorage.getItem("smartbiz_business_type") || "Retail & Grocery";
    const saleMode = localStorage.getItem("smartbiz_sale_mode") || "Rejareja";
    const cfg = getCurrentSectorConfig();

    const wrapper = document.getElementById("appWrapper");
    if (!wrapper) return;

    const menuLinks = [
        { id: "dashboard", href: "dashboard.html", icon: "📊", label: "Dashboard Kuu", roles: ["Administrator", "Manager", "Cashier"] },
        { id: "pos", href: "pos.html", icon: "🛒", label: cfg.posLabel, roles: ["Administrator", "Manager", "Cashier"] },
        { id: "inventory", href: "inventory.html", icon: cfg.icon, label: cfg.invLabel, roles: ["Administrator", "Manager"] },
        { id: "sales", href: "sales.html", icon: "🧾", label: "Sales & Risiti", roles: ["Administrator", "Manager", "Cashier"] },
        { id: "expenses", href: "expenses.html", icon: "💸", label: "Matumizi (Expenses)", roles: ["Administrator", "Manager"] },
        { id: "customers", href: "customers.html", icon: "👥", label: "Wateja & Madeni", roles: ["Administrator", "Manager", "Cashier"] },
        { id: "staff", href: "staff.html", icon: "🛡️", label: "HR & Idhini ya Watu", roles: ["Administrator"] }
    ];

    const navHtml = menuLinks
        .filter(item => item.roles.includes(role))
        .map(item => `
            <a href="${item.href}" class="menu-item ${activePage === item.id ? 'active' : ''}">
                <span class="menu-icon">${item.icon}</span> ${item.label}
            </a>
        `).join("");

    const eatDate = new Date().toLocaleDateString('sw-TZ', {
        timeZone: 'Africa/Dar_es_Salaam',
        weekday: 'long', year: 'numeric', month: 'long', day: 'numeric'
    });

    wrapper.innerHTML = `
        <div id="sidebarOverlay" class="sidebar-overlay"></div>
        <aside class="sidebar" id="mainSidebar">
            <div class="sidebar-brand">
                <h2>SmartBiz</h2>
                <span class="brand-badge">${cfg.badge}</span>
            </div>
            <div style="padding: 0 1.2rem 0.8rem; font-size: 0.78rem; color: #94a3b8; border-bottom: 1px solid rgba(255,255,255,0.08); margin-bottom: 0.5rem;">
                Sekta: <strong style="color:#5eead4;">${businessType}</strong><br>
                Mtindo: <strong style="color:#fbbf24;">${saleMode}</strong>
            </div>
            <nav class="sidebar-menu">
                ${navHtml}
            </nav>
            <div class="sidebar-footer">
                <button id="btnLogout" class="btn-logout" onclick="logoutSmartBiz()">
                    <span class="menu-icon">🚪</span> Toka Mfumoni
                </button>
            </div>
        </aside>

        <main class="main-content">
            <header class="top-navbar">
                <div class="page-title" style="display: flex; align-items: center; gap: 12px;">
                    <button id="mobileMenuBtn" class="mobile-menu-btn" aria-label="Menyu">☰</button>
                    <div>
                        <h1>${pageTitle}</h1>
                        <p>${pageSubtitle || eatDate}</p>
                    </div>
                </div>

                <div class="user-profile-section">
                    <div class="notification-dropdown-wrapper">
                        <button id="btnNotification" class="btn-notification">
                            🔔
                            <span class="notification-badge" id="notifBadgeCount" style="display: none;">0</span>
                        </button>
                        <div class="notification-dropdown" id="notificationDropdown">
                            <div class="dropdown-header">Taarifa za Mfumo (Live)</div>
                            <div class="dropdown-body" id="notifDropdownBody">
                                <div class="notification-item"><p class="notif-text" style="color:#64748b;">Inakagua...</p></div>
                            </div>
                        </div>
                    </div>

                    <div class="user-info">
                        <span class="user-name">${username}</span>
                        <span class="user-role">${role}</span>
                    </div>

                    <div class="user-avatar" style="width: 38px; height: 38px; border-radius: 50%; overflow: hidden; border: 2px solid #0d9488;">
                        <img src="assets/images/istockphoto-2243953002-1024x1024.jpg" alt="Profile" style="width: 100%; height: 100%; object-fit: cover;">
                    </div>
                </div>
            </header>

            <section id="pageBody" class="view-container"></section>
        </main>
    `;

    // Mobile Drawer & Notification Events
    const menuBtn = document.getElementById("mobileMenuBtn");
    const sidebar = document.getElementById("mainSidebar");
    const overlay = document.getElementById("sidebarOverlay");

    if (menuBtn && sidebar && overlay) {
        menuBtn.addEventListener("click", (e) => {
            e.stopPropagation();
            sidebar.classList.toggle("open");
            overlay.classList.toggle("active");
        });
        overlay.addEventListener("click", () => {
            sidebar.classList.remove("open");
            overlay.classList.remove("active");
        });
    }

    const btnNotif = document.getElementById("btnNotification");
    const dropNotif = document.getElementById("notificationDropdown");
    if (btnNotif && dropNotif) {
        btnNotif.addEventListener("click", (e) => {
            e.stopPropagation();
            dropNotif.classList.toggle("show");
        });
        document.addEventListener("click", () => dropNotif.classList.remove("show"));
    }

    loadLiveStockNotifications();
}

function logoutSmartBiz() {
    localStorage.removeItem("smartbiz_token");
    localStorage.removeItem("smartbiz_user_role");
    localStorage.removeItem("smartbiz_username");
    window.location.href = "index.html";
}

async function loadLiveStockNotifications() {
    try {
        const orders = await API.get("/products/automated-orders");
        const badge = document.getElementById("notifBadgeCount");
        const body = document.getElementById("notifDropdownBody");
        if (!badge || !body) return;

        if (!orders || orders.length === 0) {
            badge.style.display = "none";
            body.innerHTML = `<div class="notification-item"><p class="notif-text">✅ Stoki zote ziko salama.</p></div>`;
        } else {
            badge.innerText = orders.length;
            badge.style.display = "flex";
            body.innerHTML = orders.map(o => `
                <div class="notification-item unread">
                    <p class="notif-text">⚠️ <strong>${o.product_name}</strong> (${o.sku}) imebaki chini — agiza ${o.quantity} pcs.</p>
                </div>
            `).join("");
        }
    } catch (e) {}
}

function formatEATDate(rawStr) {
    if (!rawStr) return "-";
    const normalized = rawStr.endsWith("Z") ? rawStr : rawStr + "Z";
    return new Date(normalized).toLocaleString('sw-TZ', {
        timeZone: 'Africa/Dar_es_Salaam',
        year: 'numeric', month: '2-digit', day: '2-digit',
        hour: '2-digit', minute: '2-digit', second: '2-digit',
        hour12: false
    });
}
function getProductVisualHtml(prod, heightPx = 90) {
    if (prod.image_url && prod.image_url.trim().startsWith("http")) {
        return `<img src="${prod.image_url}" onerror="this.onerror=null; this.src='assets/images/login-bg.jpg';" style="width:100%; height:${heightPx}px; object-fit:cover; border-radius:6px;">`;
    }
    const cfg = getCurrentSectorConfig();
    const colors = [
        "linear-gradient(135deg, #0d9488, #0f766e)",
        "linear-gradient(135deg, #0284c7, #0369a1)",
        "linear-gradient(135deg, #7c3aed, #5b21b6)",
        "linear-gradient(135deg, #d97706, #b45309)",
        "linear-gradient(135deg, #059669, #047857)"
    ];
    const bg = colors[(prod.id || prod.name.length) % colors.length];
    const initials = (prod.name || "SB").substring(0, 2).toUpperCase();

    return `
        <div style="width:100%; height:${heightPx}px; background:${bg}; border-radius:6px; display:flex; flex-direction:column; align-items:center; justify-content:center; color:#fff; font-weight:800; letter-spacing:1px; position:relative; overflow:hidden;">
            <span style="font-size:${heightPx > 50 ? '1.35rem' : '0.85rem'};">${initials}</span>
            ${heightPx > 50 ? `<span style="font-size:0.68rem; opacity:0.85; font-weight:600; margin-top:2px;">${cfg.icon} ${prod.sku || ''}</span>` : ''}
        </div>
    `;
}

