/* Resource Monitoring & Analysis page script */

(function () {
  const { apiRequest, showToast, escapeHtml, formatNumber, formatINR, getSelectedIndustryId, destroyChart } = window.EcoPilot;

  let charts = {};

  function statusBadge(status) {
    const label = status.charAt(0).toUpperCase() + status.slice(1);
    return `<span class="status-pill status-${escapeHtml(status)}">${escapeHtml(label)}</span>`;
  }

  async function loadAnalysis() {
    const iid = getSelectedIndustryId();
    const range = document.getElementById("analysisRangeSelect").value;
    try {
      const [analytics, recs] = await Promise.all([
        apiRequest(`/api/dashboard/?industry_id=${encodeURIComponent(iid)}&range=${encodeURIComponent(range)}`),
        apiRequest(`/api/advisor/recommendations/?industry_id=${encodeURIComponent(iid)}`),
      ]);
      renderCards(analytics);
      renderCharts(analytics);
      renderInsights(recs);
    } catch (err) {
      showToast(err.message, "danger");
    }
  }

  function renderCards(data) {
    const ra = data.resource_analysis;
    const unitLabel = escapeHtml(data.industry.production_unit_label || "unit");
    const e = ra.electricity;
    const w = ra.water;
    const ws = ra.waste;

    const cardsHtml = `
      <div class="col-lg-4">
        <div class="eco-card h-100">
          <div class="eco-card-header">
            <div class="d-flex align-items-center gap-2">
              <span class="kpi-icon"><i class="bi bi-lightning-charge"></i></span>
              <div>
                <h3 class="eco-card-title">Electricity Analysis</h3>
                <div class="eco-card-subtitle">Sub-score: ${data.score.electricity_score}/100</div>
              </div>
            </div>
            ${statusBadge(e.status)}
          </div>
          <div class="eco-card-body small">
            <div class="d-flex justify-content-between py-1 border-bottom"><span>Latest Daily Usage</span><strong class="tabular-nums">${formatNumber(e.latest_daily_kwh, 1)} kWh</strong></div>
            <div class="d-flex justify-content-between py-1 border-bottom"><span>Configured Threshold</span><strong class="tabular-nums">${formatNumber(e.threshold_daily_kwh, 0)} kWh</strong></div>
            <div class="d-flex justify-content-between py-1 border-bottom"><span>Period Daily Avg</span><strong class="tabular-nums">${formatNumber(e.period_avg_daily_kwh, 1)} kWh</strong></div>
            <div class="d-flex justify-content-between py-1 border-bottom"><span>Previous Period Avg</span><strong class="tabular-nums">${formatNumber(e.previous_avg_daily_kwh, 1)} kWh</strong></div>
            <div class="d-flex justify-content-between py-1 border-bottom"><span>Historical All-Time Avg</span><strong class="tabular-nums">${formatNumber(e.historical_avg_daily_kwh, 1)} kWh</strong></div>
            <div class="d-flex justify-content-between py-1 border-bottom"><span>Intensity / ${unitLabel}</span><strong class="tabular-nums">${e.per_unit_kwh !== null ? e.per_unit_kwh + " kWh" : "—"}</strong></div>
            <div class="d-flex justify-content-between pt-1"><span>Avg Tariff</span><strong class="tabular-nums">₹${e.avg_cost_per_kwh} / kWh</strong></div>
          </div>
        </div>
      </div>

      <div class="col-lg-4">
        <div class="eco-card h-100">
          <div class="eco-card-header">
            <div class="d-flex align-items-center gap-2">
              <span class="kpi-icon"><i class="bi bi-droplet"></i></span>
              <div>
                <h3 class="eco-card-title">Water Analysis</h3>
                <div class="eco-card-subtitle">Sub-score: ${data.score.water_score}/100</div>
              </div>
            </div>
            ${statusBadge(w.status)}
          </div>
          <div class="eco-card-body small">
            <div class="d-flex justify-content-between py-1 border-bottom"><span>Latest Daily Usage</span><strong class="tabular-nums">${formatNumber(w.latest_daily_litres, 0)} L</strong></div>
            <div class="d-flex justify-content-between py-1 border-bottom"><span>Configured Threshold</span><strong class="tabular-nums">${formatNumber(w.threshold_daily_litres, 0)} L</strong></div>
            <div class="d-flex justify-content-between py-1 border-bottom"><span>Period Daily Avg</span><strong class="tabular-nums">${formatNumber(w.period_avg_daily_litres, 0)} L</strong></div>
            <div class="d-flex justify-content-between py-1 border-bottom"><span>Previous Period Avg</span><strong class="tabular-nums">${formatNumber(w.previous_avg_daily_litres, 0)} L</strong></div>
            <div class="d-flex justify-content-between py-1 border-bottom"><span>Historical All-Time Avg</span><strong class="tabular-nums">${formatNumber(w.historical_avg_daily_litres, 0)} L</strong></div>
            <div class="d-flex justify-content-between py-1 border-bottom"><span>Intensity / ${unitLabel}</span><strong class="tabular-nums">${w.per_unit_litres !== null ? w.per_unit_litres + " L" : "—"}</strong></div>
            <div class="d-flex justify-content-between pt-1"><span>Avg Water Cost</span><strong class="tabular-nums">₹${w.avg_cost_per_kl} / kL</strong></div>
          </div>
        </div>
      </div>

      <div class="col-lg-4">
        <div class="eco-card h-100">
          <div class="eco-card-header">
            <div class="d-flex align-items-center gap-2">
              <span class="kpi-icon"><i class="bi bi-recycle"></i></span>
              <div>
                <h3 class="eco-card-title">Waste Analysis</h3>
                <div class="eco-card-subtitle">Sub-score: ${data.score.waste_score}/100</div>
              </div>
            </div>
            ${statusBadge(ws.status)}
          </div>
          <div class="eco-card-body small">
            <div class="d-flex justify-content-between py-1 border-bottom"><span>Latest Daily Waste</span><strong class="tabular-nums">${formatNumber(ws.latest_daily_kg, 1)} kg</strong></div>
            <div class="d-flex justify-content-between py-1 border-bottom"><span>Configured Threshold</span><strong class="tabular-nums">${formatNumber(ws.threshold_daily_kg, 0)} kg</strong></div>
            <div class="d-flex justify-content-between py-1 border-bottom"><span>Period Daily Avg</span><strong class="tabular-nums">${formatNumber(ws.period_avg_daily_kg, 1)} kg</strong></div>
            <div class="d-flex justify-content-between py-1 border-bottom"><span>Previous Period Avg</span><strong class="tabular-nums">${formatNumber(ws.previous_avg_daily_kg, 1)} kg</strong></div>
            <div class="d-flex justify-content-between py-1 border-bottom"><span>Historical All-Time Avg</span><strong class="tabular-nums">${formatNumber(ws.historical_avg_daily_kg, 1)} kg</strong></div>
            <div class="d-flex justify-content-between py-1 border-bottom"><span>Recycling Recovery</span><strong class="tabular-nums">${ws.recycling_rate_pct}% (Target ${ws.target_recycling_pct}%)</strong></div>
            <div class="d-flex justify-content-between pt-1"><span>Intensity / ${unitLabel}</span><strong class="tabular-nums">${ws.per_unit_kg !== null ? ws.per_unit_kg + " kg" : "—"}</strong></div>
          </div>
        </div>
      </div>
    `;
    document.getElementById("independentAnalysisCards").innerHTML = cardsHtml;
  }

  function renderCharts(data) {
    const hc = data.charts.historical_comparison;
    destroyChart(charts.histCompare);
    charts.histCompare = new Chart(document.getElementById("histCompareChart"), {
      type: "bar",
      data: {
        labels: hc.labels,
        datasets: [
          { label: "Current Period Avg", data: hc.current, backgroundColor: "#14532d" },
          { label: "Previous Period Avg", data: hc.previous, backgroundColor: "#64748b" },
          { label: "Configured Baseline", data: hc.threshold, backgroundColor: "#d97706" },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: "bottom", labels: { boxWidth: 12, font: { size: 11 } } } },
        scales: { y: { beginAtZero: true } },
      },
    });

    const daily = data.charts.daily;
    destroyChart(charts.costTrend);
    charts.costTrend = new Chart(document.getElementById("costTrendChart"), {
      type: "line",
      data: {
        labels: daily.labels,
        datasets: [
          { label: "Electricity Cost (₹)", data: daily.electricity_cost_inr, borderColor: "#14532d", tension: 0.25, pointRadius: 1.5 },
          { label: "Water Cost (₹)", data: daily.water_cost_inr, borderColor: "#0284c7", tension: 0.25, pointRadius: 1.5 },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: "bottom", labels: { boxWidth: 12, font: { size: 11 } } } },
        scales: { y: { beginAtZero: true } },
      },
    });
  }

  function renderInsights(recs) {
    document.getElementById("analysisInsightsGrid").innerHTML = recs
      .map(
        (r) => `
      <div class="col-lg-4">
        <div class="p-3 border rounded bg-light h-100">
          <div class="d-flex justify-content-between align-items-center mb-2">
            <span class="fw-bold text-capitalize">${escapeHtml(r.resource_type)}</span>
            <span class="demo-badge">${r.source_mode === "llm" ? "LLM API" : "Rule Engine"}</span>
          </div>
          <div class="small fw-semibold text-dark mb-2">${escapeHtml(r.issue_detected)}</div>
          <p class="small text-secondary mb-2">${escapeHtml(r.ai_analysis)}</p>
          <div class="small text-success fw-medium">${escapeHtml(r.potential_impact)}</div>
        </div>
      </div>`
      )
      .join("");
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("analysisRangeSelect").addEventListener("change", loadAnalysis);
    document.getElementById("refreshInsightsBtn").addEventListener("click", async () => {
      const iid = getSelectedIndustryId();
      try {
        const recs = await apiRequest(`/api/advisor/recommendations/?industry_id=${encodeURIComponent(iid)}`, { method: "POST" });
        renderInsights(recs);
        showToast("AI resource analysis refreshed using latest database readings.", "success");
      } catch (err) {
        showToast(err.message, "danger");
      }
    });
    loadAnalysis();
  });
})();
