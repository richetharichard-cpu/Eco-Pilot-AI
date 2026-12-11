/* Main Overview Dashboard logic & Chart.js rendering */

(function () {
  const { apiRequest, showToast, escapeHtml, formatNumber, formatINR, getSelectedIndustryId, destroyChart } = window.EcoPilot;

  let currentRange = "30d";
  let charts = {};

  function setBarColor(el, score) {
    el.classList.remove("bg-success", "bg-warning", "bg-danger");
    if (score >= 70) el.classList.add("bg-success");
    else if (score >= 50) el.classList.add("bg-warning");
    else el.classList.add("bg-danger");
  }

  function statusBadge(status) {
    const label = status.charAt(0).toUpperCase() + status.slice(1);
    return `<span class="status-pill status-${escapeHtml(status)}">${escapeHtml(label)}</span>`;
  }

  function deltaBadge(pct) {
    if (pct === null || pct === undefined) return "No prior period baseline";
    const arrow = pct > 0 ? "+" : "";
    const tone = pct > 5 ? "text-danger" : (pct < -5 ? "text-success" : "text-secondary");
    return `<span class="${tone} fw-medium">${arrow}${pct}%</span> vs previous period`;
  }

  async function loadDashboard() {
    const industryId = getSelectedIndustryId();
    const params = new URLSearchParams({ range: currentRange });
    if (industryId) params.set("industry_id", industryId);
    if (currentRange === "custom") {
      const s = document.getElementById("customStartDate").value;
      const e = document.getElementById("customEndDate").value;
      if (s && e) {
        params.set("start_date", s);
        params.set("end_date", e);
      }
    }

    try {
      const data = await apiRequest(`/api/dashboard/?${params.toString()}`);
      renderKPIs(data);
      renderScoreAndStatus(data);
      renderCharts(data);
      renderRecentAlerts(data.recent_alerts);
    } catch (err) {
      showToast(err.message, "danger");
    }
  }

  function renderKPIs(data) {
    const k = data.kpis;
    document.getElementById("kpiElectricity").textContent = `${formatNumber(k.total_electricity_kwh, 1)} kWh`;
    document.getElementById("kpiElectricityMeta").innerHTML = deltaBadge(k.electricity_change_pct);

    document.getElementById("kpiWater").textContent = `${formatNumber(k.total_water_litres, 0)} L`;
    document.getElementById("kpiWaterMeta").innerHTML = `${formatNumber(k.total_water_kl, 2)} kL · ${deltaBadge(k.water_change_pct)}`;

    document.getElementById("kpiWaste").textContent = `${formatNumber(k.total_waste_kg, 1)} kg`;
    document.getElementById("kpiWasteMeta").innerHTML = `${formatNumber(k.total_waste_tonnes, 3)} t · ${deltaBadge(k.waste_change_pct)}`;

    document.getElementById("kpiAlerts").textContent = k.active_alerts_count;
    document.getElementById("kpiAlertsMeta").innerHTML =
      `<span class="text-danger fw-medium">${k.critical_alerts_count} Critical</span> · ` +
      `<span class="text-warning fw-medium">${k.warning_alerts_count} Warning</span>`;

    document.getElementById("kpiScore").textContent = `${k.sustainability_score} / 100`;
    document.getElementById("kpiScoreMeta").innerHTML = statusBadge(data.score.rating_color);

    document.getElementById("kpiCost").textContent = formatINR(k.estimated_total_cost_inr, 0);
    document.getElementById("kpiCostMeta").textContent =
      `Elec ${formatINR(k.electricity_cost_inr)} · Water ${formatINR(k.water_cost_inr)} · Waste ${formatINR(k.waste_cost_inr)}`;
  }

  function renderScoreAndStatus(data) {
    const s = data.score;
    document.getElementById("subScoreElec").textContent = `${s.electricity_score} / 100`;
    document.getElementById("subScoreWater").textContent = `${s.water_score} / 100`;
    document.getElementById("subScoreWaste").textContent = `${s.waste_score} / 100`;

    const bElec = document.getElementById("barElec");
    const bWater = document.getElementById("barWater");
    const bWaste = document.getElementById("barWaste");
    bElec.style.width = `${s.electricity_score}%`;
    bWater.style.width = `${s.water_score}%`;
    bWaste.style.width = `${s.waste_score}%`;
    setBarColor(bElec, s.electricity_score);
    setBarColor(bWater, s.water_score);
    setBarColor(bWaste, s.waste_score);
    document.getElementById("scoreFormulaText").textContent = s.details.formula_summary;

    const ra = data.resource_analysis;
    const rows = [
      {
        name: "Electricity",
        actual: `${formatNumber(ra.electricity.latest_daily_kwh, 1)} kWh/day`,
        expected: `${formatNumber(ra.electricity.threshold_daily_kwh, 0)} kWh/day`,
        dev: ra.electricity.latest_deviation_pct,
        status: ra.electricity.status,
      },
      {
        name: "Water",
        actual: `${formatNumber(ra.water.latest_daily_litres, 0)} L/day`,
        expected: `${formatNumber(ra.water.threshold_daily_litres, 0)} L/day`,
        dev: ra.water.latest_deviation_pct,
        status: ra.water.status,
      },
      {
        name: "Waste",
        actual: `${formatNumber(ra.waste.latest_daily_kg, 1)} kg/day`,
        expected: `${formatNumber(ra.waste.threshold_daily_kg, 0)} kg/day`,
        dev: ra.waste.latest_deviation_pct,
        status: ra.waste.status,
      },
    ];
    document.getElementById("resourceStatusBody").innerHTML = rows
      .map(
        (r) => `
        <tr>
          <td class="fw-semibold">${r.name}</td>
          <td class="tabular-nums">${r.actual}</td>
          <td class="tabular-nums text-secondary">${r.expected}</td>
          <td class="tabular-nums fw-semibold ${r.dev > 0 ? "text-danger" : "text-success"}">${r.dev > 0 ? "+" : ""}${r.dev}%</td>
          <td>${statusBadge(r.status)}</td>
        </tr>`
      )
      .join("");
  }

  function renderCharts(data) {
    const daily = data.charts.daily;
    const monthly = data.charts.monthly;

    const commonOpts = {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { position: "bottom", labels: { boxWidth: 12, font: { size: 11 } } } },
      scales: { x: { grid: { display: false }, ticks: { maxTicksLimit: 8, font: { size: 11 } } }, y: { beginAtZero: true } },
    };

    // 1. Electricity Daily Trend
    destroyChart(charts.elecTrend);
    charts.elecTrend = new Chart(document.getElementById("elecTrendChart"), {
      type: "line",
      data: {
        labels: daily.labels,
        datasets: [
          { label: "Actual (kWh)", data: daily.electricity_kwh, borderColor: "#14532d", backgroundColor: "rgba(20,83,45,0.08)", fill: true, tension: 0.25, pointRadius: 2 },
          { label: "Threshold (kWh)", data: daily.electricity_threshold, borderColor: "#dc2626", borderDash: [5, 5], pointRadius: 0 },
        ],
      },
      options: commonOpts,
    });

    // 2. Monthly Electricity & Cost
    destroyChart(charts.elecMonthly);
    charts.elecMonthly = new Chart(document.getElementById("elecMonthlyChart"), {
      type: "bar",
      data: {
        labels: monthly.labels,
        datasets: [
          { label: "Electricity (kWh)", data: monthly.electricity_kwh, backgroundColor: "#15803d", yAxisID: "y" },
          { label: "Cost (₹)", data: monthly.electricity_cost_inr, type: "line", borderColor: "#d97706", yAxisID: "y1", tension: 0.2 },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: "bottom", labels: { boxWidth: 12, font: { size: 11 } } } },
        scales: {
          y: { beginAtZero: true, position: "left", title: { display: true, text: "kWh" } },
          y1: { beginAtZero: true, position: "right", grid: { drawOnChartArea: false }, title: { display: true, text: "₹" } },
        },
      },
    });

    // 3. Water Trend
    destroyChart(charts.waterTrend);
    charts.waterTrend = new Chart(document.getElementById("waterTrendChart"), {
      type: "line",
      data: {
        labels: daily.labels,
        datasets: [
          { label: "Water Usage (L)", data: daily.water_litres, borderColor: "#0f766e", backgroundColor: "rgba(15,118,110,0.09)", fill: true, tension: 0.25, pointRadius: 2 },
          { label: "Threshold (L)", data: daily.water_threshold, borderColor: "#d97706", borderDash: [5, 5], pointRadius: 0 },
        ],
      },
      options: commonOpts,
    });

    // 4. Water Source Distribution
    destroyChart(charts.waterSource);
    charts.waterSource = new Chart(document.getElementById("waterSourceChart"), {
      type: "doughnut",
      data: {
        labels: data.charts.water_sources.labels,
        datasets: [{ data: data.charts.water_sources.values, backgroundColor: ["#14532d", "#0284c7", "#d97706", "#22c55e"] }],
      },
      options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: "bottom", labels: { boxWidth: 10, font: { size: 10 } } } } },
    });

    // 5. Water Monthly
    destroyChart(charts.waterMonthly);
    charts.waterMonthly = new Chart(document.getElementById("waterMonthlyChart"), {
      type: "bar",
      data: {
        labels: monthly.labels,
        datasets: [{ label: "Water (kL)", data: monthly.water_kl, backgroundColor: "#0f766e" }],
      },
      options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: "bottom", labels: { boxWidth: 10, font: { size: 10 } } } }, scales: { y: { beginAtZero: true } } },
    });

    // 6. Waste Trend
    destroyChart(charts.wasteTrend);
    charts.wasteTrend = new Chart(document.getElementById("wasteTrendChart"), {
      type: "line",
      data: {
        labels: daily.labels,
        datasets: [
          { label: "Total Waste (kg)", data: daily.waste_total_kg, borderColor: "#334155", tension: 0.25, pointRadius: 2 },
          { label: "Recyclable (kg)", data: daily.waste_recyclable_kg, borderColor: "#16a34a", tension: 0.25, pointRadius: 1.5 },
          { label: "Threshold (kg)", data: daily.waste_threshold, borderColor: "#dc2626", borderDash: [5, 5], pointRadius: 0 },
        ],
      },
      options: commonOpts,
    });

    // 7. Waste Split
    destroyChart(charts.wasteSplit);
    charts.wasteSplit = new Chart(document.getElementById("wasteSplitChart"), {
      type: "bar",
      data: {
        labels: data.charts.waste_breakdown.labels,
        datasets: [{ label: "Waste (kg)", data: data.charts.waste_breakdown.values, backgroundColor: ["#15803d", "#dc2626", "#d97706"] }],
      },
      options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true } } },
    });

    // 8. Resource Consumption Comparison (% of threshold)
    destroyChart(charts.resCompare);
    const comp = data.charts.resource_comparison_index;
    charts.resCompare = new Chart(document.getElementById("resourceCompareChart"), {
      type: "bar",
      data: {
        labels: comp.labels,
        datasets: [
          { label: "Actual % of Baseline", data: comp.current_pct_of_threshold, backgroundColor: comp.current_pct_of_threshold.map((v) => (v >= 125 ? "#dc2626" : v >= 110 ? "#d97706" : "#15803d")) },
          { label: "Target (100%)", data: comp.threshold_baseline, type: "line", borderColor: "#475569", borderDash: [4, 4], pointRadius: 0 },
        ],
      },
      options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: "bottom", labels: { boxWidth: 10, font: { size: 10 } } } }, scales: { y: { beginAtZero: true } } },
    });

    // 9. Industry Sustainability Comparison
    destroyChart(charts.indPerf);
    const inds = data.charts.industry_comparison;
    charts.indPerf = new Chart(document.getElementById("industryPerfChart"), {
      type: "bar",
      data: {
        labels: inds.map((i) => i.name.split(" ").slice(0, 2).join(" ")),
        datasets: [{ label: "Score / 100", data: inds.map((i) => i.overall_score), backgroundColor: "#14532d" }],
      },
      options: { indexAxis: "y", responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { x: { min: 0, max: 100 } } },
    });

    // 10. Alert Severity Distribution
    destroyChart(charts.alertDist);
    const ad = data.charts.alert_severity_distribution;
    charts.alertDist = new Chart(document.getElementById("alertDistChart"), {
      type: "doughnut",
      data: {
        labels: ["Critical", "Warning", "Resolved"],
        datasets: [{ data: [ad.critical, ad.warning, ad.resolved], backgroundColor: ["#dc2626", "#d97706", "#16a34a"] }],
      },
      options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: "bottom", labels: { boxWidth: 10, font: { size: 10 } } } } },
    });
  }

  function renderRecentAlerts(alerts) {
    const tbody = document.getElementById("recentAlertsBody");
    if (!alerts || alerts.length === 0) {
      tbody.innerHTML = `<tr><td colspan="6" class="text-center text-success py-4"><i class="bi bi-check-circle me-1"></i> No active alerts. All resources within threshold.</td></tr>`;
      return;
    }
    tbody.innerHTML = alerts
      .map(
        (a) => `
      <tr>
        <td class="fw-semibold text-capitalize">${escapeHtml(a.resource_type)}</td>
        <td>${statusBadge(a.severity)}</td>
        <td class="tabular-nums">${formatNumber(a.actual_consumption, 1)} vs ${formatNumber(a.expected_consumption, 1)} ${escapeHtml(a.unit)}</td>
        <td class="tabular-nums fw-semibold text-danger">+${a.deviation_pct}%</td>
        <td class="small" style="max-width:340px;">
          <div class="text-dark">${escapeHtml(a.reason)}</div>
          <div class="text-muted mt-1">${escapeHtml(a.recommendation)}</div>
        </td>
        <td>${statusBadge(a.status)}</td>
      </tr>`
      )
      .join("");
  }

  document.addEventListener("DOMContentLoaded", () => {
    const btns = document.querySelectorAll(".range-btn");
    const customBox = document.getElementById("customDateInputs");
    btns.forEach((btn) => {
      btn.addEventListener("click", () => {
        btns.forEach((b) => {
          b.classList.remove("btn-eco-primary", "active");
          b.classList.add("btn-eco-outline");
        });
        btn.classList.remove("btn-eco-outline");
        btn.classList.add("btn-eco-primary", "active");
        currentRange = btn.dataset.range;
        if (currentRange === "custom") {
          customBox.classList.remove("d-none");
          customBox.classList.add("d-flex");
        } else {
          customBox.classList.add("d-none");
          customBox.classList.remove("d-flex");
          loadDashboard();
        }
      });
    });

    document.getElementById("applyCustomDateBtn").addEventListener("click", loadDashboard);
    loadDashboard();
  });
})();
