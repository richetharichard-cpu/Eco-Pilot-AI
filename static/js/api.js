/* Shared REST API client, CSRF helper, formatters, and toast alerts */

window.EcoPilot = (function () {
  function getCsrfToken() {
    const match = document.cookie.match(/csrftoken=([^;]+)/);
    if (match) return decodeURIComponent(match[1]);
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") : "";
  }

  async function apiRequest(url, options = {}) {
    const method = (options.method || "GET").toUpperCase();
    const headers = Object.assign(
      { "Accept": "application/json" },
      options.headers || {}
    );
    if (method !== "GET" && method !== "HEAD") {
      headers["X-CSRFToken"] = getCsrfToken();
      if (!(options.body instanceof FormData)) {
        headers["Content-Type"] = "application/json";
      }
    }

    const resp = await fetch(url, {
      method,
      headers,
      body: options.body && typeof options.body === "object" && !(options.body instanceof FormData)
        ? JSON.stringify(options.body)
        : options.body,
      credentials: "same-origin",
    });

    const contentType = resp.headers.get("content-type") || "";
    const data = contentType.includes("application/json")
      ? await resp.json()
      : await resp.text();

    if (!resp.ok) {
      let msg = "Request failed.";
      if (typeof data === "object" && data !== null) {
        if (data.detail) {
          msg = data.detail;
        } else {
          msg = Object.entries(data)
            .map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join(", ") : v}`)
            .join(" | ");
        }
      } else if (typeof data === "string" && data) {
        msg = data;
      }
      throw new Error(msg);
    }
    return data;
  }

  function showToast(message, type = "success") {
    let stack = document.getElementById("ecoToastStack");
    if (!stack) {
      stack = document.createElement("div");
      stack.id = "ecoToastStack";
      stack.className = "eco-toast-stack";
      document.body.appendChild(stack);
    }
    const toneMap = {
      success: "alert-success border-success-subtle",
      warning: "alert-warning border-warning-subtle",
      danger: "alert-danger border-danger-subtle",
      info: "alert-info border-info-subtle",
    };
    const div = document.createElement("div");
    div.className = `alert ${toneMap[type] || toneMap.info} shadow-sm mb-0 py-2 px-3 small d-flex align-items-start justify-content-between gap-2`;
    div.innerHTML = `<span>${escapeHtml(message)}</span><button type="button" class="btn-close btn-sm" aria-label="Close"></button>`;
    div.querySelector(".btn-close").addEventListener("click", () => div.remove());
    stack.appendChild(div);
    setTimeout(() => div.remove(), 5500);
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function formatNumber(num, decimals = 0) {
    if (num === null || num === undefined || Number.isNaN(Number(num))) return "—";
    return Number(num).toLocaleString("en-IN", {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    });
  }

  function formatINR(num, decimals = 0) {
    if (num === null || num === undefined || Number.isNaN(Number(num))) return "—";
    return "₹" + formatNumber(num, decimals);
  }

  function getSelectedIndustryId() {
    const sel = document.getElementById("globalIndustrySelect");
    return sel ? sel.value : "";
  }

  function destroyChart(instance) {
    if (instance && typeof instance.destroy === "function") {
      instance.destroy();
    }
  }

  // Mobile sidebar drawer
  document.addEventListener("DOMContentLoaded", () => {
    const toggleBtn = document.getElementById("sidebarToggleBtn");
    const sidebar = document.getElementById("appSidebar");
    const backdrop = document.getElementById("sidebarBackdrop");
    if (toggleBtn && sidebar && backdrop) {
      const close = () => {
        sidebar.classList.remove("open");
        backdrop.classList.remove("open");
      };
      toggleBtn.addEventListener("click", () => {
        sidebar.classList.toggle("open");
        backdrop.classList.toggle("open");
      });
      backdrop.addEventListener("click", close);
    }

    const industrySelect = document.getElementById("globalIndustrySelect");
    if (industrySelect) {
      industrySelect.addEventListener("change", (e) => {
        const nextUrl = window.location.pathname + window.location.search;
        window.location.href = `/switch-industry/${e.target.value}/?next=${encodeURIComponent(nextUrl)}`;
      });
    }
  });

  return {
    apiRequest,
    showToast,
    escapeHtml,
    formatNumber,
    formatINR,
    getSelectedIndustryId,
    destroyChart,
  };
})();
