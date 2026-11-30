// =========================================================================
// SMARTBIZ SYSTEM - HIGH-SPEED CACHED API CONNECTOR
// =========================================================================
const API_BASE_URL = "https://mfumo-wa-mauzo-ya-bidhaa-za-biashara-yako.onrender.com";


// Hifadhi ya muda mfupi ya kasi (In-memory cache)
const SMARTBIZ_CACHE = new Map();
const CACHE_TTL_MS = 120000; // Sekunde 120 (Dakika 2)

function clearSmartbizCache() {
    SMARTBIZ_CACHE.clear();
}

const API = {
    // 1. FAST GET METHOD WITH INSTANT CACHE
    async get(endpoint, forceRefresh = false) {
        const token = localStorage.getItem("smartbiz_token") || sessionStorage.getItem("smartbiz_token");
        const headers = { "Accept": "application/json" };
        if (token) headers["Authorization"] = `Bearer ${token}`;

        // Kama data ipo kwenye cache na haijazeeka, irudishe PAPO HAPO!
        const cached = SMARTBIZ_CACHE.get(endpoint);
        if (!forceRefresh && cached && (Date.now() - cached.timestamp < CACHE_TTL_MS)) {
            return cached.data;
        }

        try {
            const response = await fetch(`${API_BASE_URL}${endpoint}`, { method: "GET", headers: headers });
            const result = await response.json();
            if (!response.ok) throw new Error(result.detail || "Imeshindikana kuvuta data kutoka database.");
            
            // Hifadhi kwenye cache kwa matumizi ya haraka baadaye
            SMARTBIZ_CACHE.set(endpoint, { data: result, timestamp: Date.now() });
            return result;
        } catch (error) {
            console.error(`GET Failure [${endpoint}]:`, error);
            throw error;
        }
    },

    // 2. STANDARD POST METHOD (INASAFISHA CACHE KIOTOMATIKI)
    async post(endpoint, data, isOAuthForm = false) {
        const token = localStorage.getItem("smartbiz_token") || sessionStorage.getItem("smartbiz_token");
        const headers = {};
        if (!isOAuthForm) headers["Content-Type"] = "application/json";
        if (token) headers["Authorization"] = `Bearer ${token}`;

        try {
            const response = await fetch(`${API_BASE_URL}${endpoint}`, {
                method: "POST",
                headers: headers,
                body: isOAuthForm ? data : JSON.stringify(data)
            });
            const result = await response.json();
            if (!response.ok) throw new Error(result.detail || "Imeshindikana kuhifadhi data.");
            clearSmartbizCache();
            return result;
        } catch (error) {
            console.error(`POST Failure [${endpoint}]:`, error);
            throw error;
        }
    },

    // 3. STANDARD PATCH METHOD
    async patch(endpoint, data) {
        const token = localStorage.getItem("smartbiz_token") || sessionStorage.getItem("smartbiz_token");
        const headers = { "Content-Type": "application/json" };
        if (token) headers["Authorization"] = `Bearer ${token}`;

        try {
            const response = await fetch(`${API_BASE_URL}${endpoint}`, {
                method: "PATCH",
                headers: headers,
                body: JSON.stringify(data)
            });
            const result = await response.json();
            if (!response.ok) throw new Error(result.detail || "Imeshindikana kusasisha data.");
            clearSmartbizCache();
            return result;
        } catch (error) {
            console.error(`PATCH Failure [${endpoint}]:`, error);
            throw error;
        }
    },

    // 4. STANDARD PUT METHOD
    async put(endpoint, data) {
        const token = localStorage.getItem("smartbiz_token") || sessionStorage.getItem("smartbiz_token");
        const headers = { "Content-Type": "application/json" };
        if (token) headers["Authorization"] = `Bearer ${token}`;

        try {
            const response = await fetch(`${API_BASE_URL}${endpoint}`, {
                method: "PUT",
                headers: headers,
                body: JSON.stringify(data)
            });
            const result = await response.json();
            if (!response.ok) throw new Error(result.detail || "Imeshindikana kuhariri taarifa hizi.");
            clearSmartbizCache();
            return result;
        } catch (error) {
            console.error(`PUT Failure [${endpoint}]:`, error);
            throw error;
        }
    },

    // 5. STANDARD DELETE METHOD
    async delete(endpoint) {
        const token = localStorage.getItem("smartbiz_token") || sessionStorage.getItem("smartbiz_token");
        const headers = { "Accept": "application/json" };
        if (token) headers["Authorization"] = `Bearer ${token}`;

        try {
            const response = await fetch(`${API_BASE_URL}${endpoint}`, { method: "DELETE", headers: headers });
            const result = await response.json();
            if (!response.ok) throw new Error(result.detail || "Imeshindikana kufuta muamala huu.");
            clearSmartbizCache();
            return result;
        } catch (error) {
            console.error(`DELETE Failure [${endpoint}]:`, error);
            throw error;
        }
    }
};
