/* Reports preview & PDF/CSV link manager */

(function () {
  const { apiRequest, showToast, escapeHtml, formatNumber, formatINR, getSelectedIndustryId } = window.EcoPilot;
  let currentPeriod = "monthly";

  function updateDownloadLinks() {
    const iid = getSelectedIndustryId();
    document.getElementById("downloadPdfBtn").href = `/api/reports/pdf/?industry_id=${encodeURIComponent(iid)}&period=${currentPeriod}`;
    document.getElementById("downloadCsvBtn").href = `/api/reports/csv/?industry_id=${encodeURIComponent(iid)}&period=${currentPeriod}`;
  }

  async function loadReport() {
    updateDownloadLinks();
    const iid = getSelectedIndustryId();
    try {
      const rep = await apiRequest(`/api/reports/?industry_id=${encodeURIComponent(iid)}&period=${currentPeriod}`);
      const a = rep.analytics;
      const k = a.kpis;
      document.getElementById("reportHeaderTitle").textContent =
        `${currentPeriod.charAt(0).toUpperCase() + currentPeriod.slice(1)} Sustainability Report — ${a.industry.name}`;
      document.getElementById("reportHeaderMeta").textContent =
        `Window: ${a.filter.start_date} to ${a.filter.end_date} · Generated ${rep.generated_at}`;

      document.getElementById("reportSummaryGrid").innerHTML = `
        <div class="col-md-3"><div class="p-3 border rounded bg-light"><div class="small text-muted">Electricity</div><div class="h5 fw-bold mb-0 tabular-nums">${formatNumber(k.total_electricity_kwh, 1)} kWh</div><div class="small text-secondary">${formatINR(k.electricity_cost_inr)}</div></div></div>
        <div class="col-md-3"><div class="p-3 border rounded bg-light"><div class="small text-muted">Water</div><div class="h5 fw-bold mb-0 tabular-nums">${formatNumber(k.total_water_litres, 0)} L</div><div class="small text-secondary">${formatNumber(k.total_water_kl, 2)} kL · ${formatINR(k.water_cost_inr)}</div></div></div>
        <div class="col-md-3"><div class="p-3 border rounded bg-light"><div class="small text-muted">Waste</div><div class="h5 fw-bold mb-0 tabular-nums">${formatNumber(k.total_waste_kg, 1)} kg</div><div class="small text-secondary">${formatNumber(k.total_waste_tonnes, 3)} t · ${formatINR(k.waste_cost_inr)}</div></div></div>
        <div class="col-md-3"><div class="p-3 border rounded bg-light"><div class="small text-muted">Sustainability Score</div><div class="h5 fw-bold mb-0 tabular-nums">${k.sustainability_score} / 100</div><div class="small text-secondary">${escapeHtml(k.sustainability_rating)}</div></div></div>
      `;

      document.getElementById("reportAlertsBody").innerHTML = rep.alerts.length
        ? rep.alerts.slice(0, 8).map((al) => `
          <tr>
            <td>${escapeHtml(al.resource)}</td>
            <td><span class="status-pill status-${al.severity.toLowerCase()}">${escapeHtml(al.severity)}</span></td>
            <td class="tabular-nums small">${escapeHtml(al.actual)} / ${escapeHtml(al.expected)}</td>
            <td class="tabular-nums fw-semibold text-danger">${escapeHtml(al.deviation)}</td>
          </tr>`).join("")
        : `<tr><td colspan="4" class="text-center text-muted py-3">No alerts recorded.</td></tr>`;

      document.getElementById("reportRecsBody").innerHTML = rep.recommendations.map((r) => `
        <div class="mb-3 pb-2 border-bottom">
          <div class="fw-bold small">${escapeHtml(r.resource)}</div>
          <div class="small text-dark">${escapeHtml(r.issue)}</div>
          <div class="small text-success mt-1">${escapeHtml(r.impact)}</div>
        </div>`).join("");
    } catch (err) {
      showToast(err.message, "danger");
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll(".report-period-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll(".report-period-btn").forEach((b) => {
          b.classList.remove("btn-eco-primary", "active");
          b.classList.add("btn-eco-outline");
        });
        btn.classList.remove("btn-eco-outline");
        btn.classList.add("btn-eco-primary", "active");
        currentPeriod = btn.dataset.period;
        loadReport();
      });
    });
    loadReport();
  });
})();
