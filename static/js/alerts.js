/* Alert Management page script */

(function () {
  const { apiRequest, showToast, escapeHtml, formatNumber, getSelectedIndustryId } = window.EcoPilot;

  let allAlerts = [];
  let activeFilter = "all";

  function badge(type) {
    return `<span class="status-pill status-${escapeHtml(type)}">${escapeHtml(type.toUpperCase())}</span>`;
  }

  async function loadAlerts() {
    const iid = getSelectedIndustryId();
    try {
      allAlerts = await apiRequest(`/api/alerts/?industry_id=${encodeURIComponent(iid)}`);
      updateCounts();
      renderAlerts();
    } catch (err) {
      showToast(err.message, "danger");
    }
  }

  function updateCounts() {
    const crit = allAlerts.filter((a) => a.status !== "resolved" && a.severity === "critical").length;
    const warn = allAlerts.filter((a) => a.status !== "resolved" && a.severity === "warning").length;
    const res = allAlerts.filter((a) => a.status === "resolved").length;
    document.getElementById("countCritical").textContent = crit;
    document.getElementById("countWarning").textContent = warn;
    document.getElementById("countResolved").textContent = res;
  }

  function renderAlerts() {
    const container = document.getElementById("alertsContainer");
    let list = allAlerts;
    if (activeFilter === "critical") list = allAlerts.filter((a) => a.severity === "critical" && a.status !== "resolved");
    else if (activeFilter === "warning") list = allAlerts.filter((a) => a.severity === "warning" && a.status !== "resolved");
    else if (activeFilter === "resolved") list = allAlerts.filter((a) => a.status === "resolved");

    if (!list.length) {
      container.innerHTML = `<div class="text-center text-muted py-4">No alerts match the selected filter.</div>`;
      return;
    }

    container.innerHTML = `<div class="d-flex flex-column gap-3">` + list.map((a) => {
      const borderClass = a.status === "resolved" ? "border-success-subtle" : (a.severity === "critical" ? "border-danger-subtle" : "border-warning-subtle");
      const dt = new Date(a.updated_at).toLocaleString("en-IN");
      return `
        <div class="p-3 border rounded ${borderClass} bg-white">
          <div class="d-flex flex-wrap justify-content-between align-items-start gap-2 mb-2">
            <div>
              <div class="d-flex flex-wrap align-items-center gap-2">
                ${badge(a.severity)}
                ${badge(a.status)}
                <span class="fw-bold text-dark text-capitalize">${escapeHtml(a.resource_type)}</span>
                <span class="small text-muted">· ${escapeHtml(a.industry_name)}</span>
              </div>
              <div class="fw-semibold mt-1">${escapeHtml(a.title)}</div>
            </div>
            <div class="text-end small text-muted">
              <div class="mono">${escapeHtml(dt)}</div>
              <div>Occurrences consolidated: <strong>${a.occurrence_count}</strong></div>
            </div>
          </div>

          <div class="row g-2 small bg-light rounded p-2 mb-2 border">
            <div class="col-sm-4"><strong>Actual:</strong> <span class="tabular-nums">${formatNumber(a.actual_consumption, 1)} ${escapeHtml(a.unit)}</span></div>
            <div class="col-sm-4"><strong>Expected:</strong> <span class="tabular-nums">${formatNumber(a.expected_consumption, 1)} ${escapeHtml(a.unit)}</span></div>
            <div class="col-sm-4"><strong>Deviation:</strong> <span class="tabular-nums fw-bold text-danger">+${a.deviation_pct}%</span></div>
          </div>

          <div class="small mb-1"><strong>Reason:</strong> ${escapeHtml(a.reason)}</div>
          <div class="small text-secondary mb-3"><strong>AI Recommendation:</strong> ${escapeHtml(a.recommendation)}</div>

          <div class="d-flex flex-wrap gap-2">
            ${a.status === "active" ? `<button class="btn btn-sm btn-eco-outline" onclick="window._ackAlert(${a.id})"><i class="bi bi-eye me-1"></i> Acknowledge</button>` : ""}
            ${a.status !== "resolved" ? `<button class="btn btn-sm btn-eco-primary" onclick="window._resolveAlert(${a.id})"><i class="bi bi-check2-circle me-1"></i> Mark Resolved</button>` : `<span class="small text-success fw-medium"><i class="bi bi-check2-all me-1"></i> Resolved</span>`}
          </div>
        </div>`;
    }).join("") + `</div>`;
  }

  window._ackAlert = async function (id) {
    try {
      const res = await apiRequest(`/api/alerts/${id}/acknowledge/`, { method: "POST" });
      showToast(res.message, "info");
      await loadAlerts();
    } catch (err) {
      showToast(err.message, "danger");
    }
  };

  window._resolveAlert = async function (id) {
    try {
      const res = await apiRequest(`/api/alerts/${id}/resolve/`, { method: "POST" });
      showToast(res.message, "success");
      await loadAlerts();
    } catch (err) {
      showToast(err.message, "danger");
    }
  };

  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll("#alertFilterTabs button").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll("#alertFilterTabs button").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        activeFilter = btn.dataset.filter;
        renderAlerts();
      });
    });
    loadAlerts();
  });
})();
