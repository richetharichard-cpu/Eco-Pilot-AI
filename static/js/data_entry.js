/* Stage 1 & 2 Resource Data Entry, Validation, Edit & Delete */

(function () {
  const { apiRequest, showToast, escapeHtml, formatNumber, formatINR } = window.EcoPilot;

  let activeHistory = "electricity";
  let cachedReadings = { electricity: [], water: [], waste: [] };

  function todayIso() {
    return new Date().toISOString().split("T")[0];
  }

  function currentIndustryId() {
    return document.getElementById("entryIndustrySelect").value;
  }

  async function loadReadings(type) {
    const iid = currentIndustryId();
    try {
      const data = await apiRequest(`/api/${type}/?industry_id=${encodeURIComponent(iid)}`);
      cachedReadings[type] = data;
      if (type === activeHistory) renderHistoryTable();
    } catch (err) {
      showToast(err.message, "danger");
    }
  }

  function renderHistoryTable() {
    const head = document.getElementById("historyTableHead");
    const body = document.getElementById("historyTableBody");
    const rows = cachedReadings[activeHistory] || [];

    if (activeHistory === "electricity") {
      head.innerHTML = `<tr><th>Date</th><th>Period</th><th>Consumption</th><th>Bill (₹)</th><th>Op. Hours</th><th>Production</th><th>Source</th><th class="text-end">Actions</th></tr>`;
      body.innerHTML = rows.length
        ? rows.map((r) => `
          <tr>
            <td class="mono">${escapeHtml(r.reporting_date)}</td>
            <td class="text-capitalize">${escapeHtml(r.granularity)}</td>
            <td class="tabular-nums fw-semibold">${formatNumber(r.consumption_kwh, 1)} kWh</td>
            <td class="tabular-nums">${formatINR(r.bill_amount_inr, 0)}</td>
            <td class="tabular-nums">${formatNumber(r.operating_hours, 1)} hrs</td>
            <td class="tabular-nums">${formatNumber(r.production_quantity, 0)}</td>
            <td>${r.is_simulated ? '<span class="demo-badge">Simulated</span>' : '<span class="status-pill status-normal">Manual</span>'}</td>
            <td class="text-end text-nowrap">
              <button class="btn btn-sm btn-outline-secondary me-1" onclick="window._editReading('electricity', ${r.id})"><i class="bi bi-pencil"></i></button>
              <button class="btn btn-sm btn-outline-danger" onclick="window._deleteReading('electricity', ${r.id})"><i class="bi bi-trash"></i></button>
            </td>
          </tr>`).join("")
        : `<tr><td colspan="8" class="text-center text-muted py-4">No electricity readings yet.</td></tr>`;
    } else if (activeHistory === "water") {
      head.innerHTML = `<tr><th>Date</th><th>Period</th><th>Consumption</th><th>Source Type</th><th>Bill (₹)</th><th>Production</th><th>Tag</th><th class="text-end">Actions</th></tr>`;
      body.innerHTML = rows.length
        ? rows.map((r) => `
          <tr>
            <td class="mono">${escapeHtml(r.reporting_date)}</td>
            <td class="text-capitalize">${escapeHtml(r.granularity)}</td>
            <td class="tabular-nums fw-semibold">${formatNumber(r.consumption_litres, 0)} L</td>
            <td>${escapeHtml(r.water_source)}</td>
            <td class="tabular-nums">${formatINR(r.bill_amount_inr, 0)}</td>
            <td class="tabular-nums">${formatNumber(r.production_quantity, 0)}</td>
            <td>${r.is_simulated ? '<span class="demo-badge">Simulated</span>' : '<span class="status-pill status-normal">Manual</span>'}</td>
            <td class="text-end text-nowrap">
              <button class="btn btn-sm btn-outline-secondary me-1" onclick="window._editReading('water', ${r.id})"><i class="bi bi-pencil"></i></button>
              <button class="btn btn-sm btn-outline-danger" onclick="window._deleteReading('water', ${r.id})"><i class="bi bi-trash"></i></button>
            </td>
          </tr>`).join("")
        : `<tr><td colspan="8" class="text-center text-muted py-4">No water readings yet.</td></tr>`;
    } else {
      head.innerHTML = `<tr><th>Date</th><th>Period</th><th>Total Waste</th><th>Recyclable</th><th>Non-Recyclable</th><th>Organic</th><th>Recovery %</th><th class="text-end">Actions</th></tr>`;
      body.innerHTML = rows.length
        ? rows.map((r) => `
          <tr>
            <td class="mono">${escapeHtml(r.reporting_date)}</td>
            <td class="text-capitalize">${escapeHtml(r.granularity)}</td>
            <td class="tabular-nums fw-semibold">${formatNumber(r.total_waste_kg, 1)} kg</td>
            <td class="tabular-nums text-success">${formatNumber(r.recyclable_waste_kg, 1)} kg</td>
            <td class="tabular-nums text-danger">${formatNumber(r.non_recyclable_waste_kg, 1)} kg</td>
            <td class="tabular-nums">${formatNumber(r.organic_waste_kg, 1)} kg</td>
            <td class="tabular-nums fw-semibold">${r.recycling_rate_pct}%</td>
            <td class="text-end text-nowrap">
              <button class="btn btn-sm btn-outline-secondary me-1" onclick="window._editReading('waste', ${r.id})"><i class="bi bi-pencil"></i></button>
              <button class="btn btn-sm btn-outline-danger" onclick="window._deleteReading('waste', ${r.id})"><i class="bi bi-trash"></i></button>
            </td>
          </tr>`).join("")
        : `<tr><td colspan="8" class="text-center text-muted py-4">No waste readings yet.</td></tr>`;
    }
  }

  function resetForm(type) {
    if (type === "electricity") {
      document.getElementById("electricityForm").reset();
      document.getElementById("elecEditId").value = "";
      document.getElementById("elecDate").value = todayIso();
      document.getElementById("elecSubmitBtn").textContent = "Submit Electricity Reading";
      document.getElementById("elecCancelEditBtn").classList.add("d-none");
    } else if (type === "water") {
      document.getElementById("waterForm").reset();
      document.getElementById("waterEditId").value = "";
      document.getElementById("waterDate").value = todayIso();
      document.getElementById("waterSubmitBtn").textContent = "Submit Water Reading";
      document.getElementById("waterCancelEditBtn").classList.add("d-none");
    } else {
      document.getElementById("wasteForm").reset();
      document.getElementById("wasteEditId").value = "";
      document.getElementById("wasteDate").value = todayIso();
      document.getElementById("wasteSubmitBtn").textContent = "Submit Waste Reading";
      document.getElementById("wasteCancelEditBtn").classList.add("d-none");
    }
  }

  window._editReading = function (type, id) {
    const rec = (cachedReadings[type] || []).find((r) => r.id === id);
    if (!rec) return;

    const tabMap = { electricity: "#paneElectricity", water: "#paneWater", waste: "#paneWaste" };
    const tabTrigger = document.querySelector(`[data-bs-target="${tabMap[type]}"]`);
    if (tabTrigger) bootstrap.Tab.getOrCreateInstance(tabTrigger).show();

    if (type === "electricity") {
      document.getElementById("elecEditId").value = rec.id;
      document.getElementById("elecDate").value = rec.reporting_date;
      document.getElementById("elecGranularity").value = rec.granularity;
      document.getElementById("elecKwh").value = rec.consumption_kwh;
      document.getElementById("elecBill").value = rec.bill_amount_inr;
      document.getElementById("elecHours").value = rec.operating_hours;
      document.getElementById("elecProd").value = rec.production_quantity;
      document.getElementById("elecNotes").value = rec.notes || "";
      document.getElementById("elecSubmitBtn").textContent = "Update Electricity Reading";
      document.getElementById("elecCancelEditBtn").classList.remove("d-none");
    } else if (type === "water") {
      document.getElementById("waterEditId").value = rec.id;
      document.getElementById("waterDate").value = rec.reporting_date;
      document.getElementById("waterGranularity").value = rec.granularity;
      document.getElementById("waterLitres").value = rec.consumption_litres;
      document.getElementById("waterBill").value = rec.bill_amount_inr;
      document.getElementById("waterSource").value = rec.water_source;
      document.getElementById("waterProd").value = rec.production_quantity;
      document.getElementById("waterNotes").value = rec.notes || "";
      document.getElementById("waterSubmitBtn").textContent = "Update Water Reading";
      document.getElementById("waterCancelEditBtn").classList.remove("d-none");
    } else {
      document.getElementById("wasteEditId").value = rec.id;
      document.getElementById("wasteDate").value = rec.reporting_date;
      document.getElementById("wasteGranularity").value = rec.granularity;
      document.getElementById("wasteTotal").value = rec.total_waste_kg;
      document.getElementById("wasteRecyclable").value = rec.recyclable_waste_kg;
      document.getElementById("wasteNonRecyclable").value = rec.non_recyclable_waste_kg;
      document.getElementById("wasteOrganic").value = rec.organic_waste_kg;
      document.getElementById("wasteProd").value = rec.production_quantity || 0;
      document.getElementById("wasteNotes").value = rec.notes || "";
      document.getElementById("wasteSubmitBtn").textContent = "Update Waste Reading";
      document.getElementById("wasteCancelEditBtn").classList.remove("d-none");
    }
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  window._deleteReading = async function (type, id) {
    if (!confirm("Delete this resource reading permanently?")) return;
    try {
      const res = await apiRequest(`/api/${type}/${id}/`, { method: "DELETE" });
      showToast(res.message || "Reading deleted.", "info");
      await loadReadings(type);
    } catch (err) {
      showToast(err.message, "danger");
    }
  };

  function handleAlertToast(res) {
    showToast(res.message, "success");
    if (res.alert_severity === "critical") {
      showToast(`CRITICAL ALERT GENERATED: ${res.alert.title}`, "danger");
    } else if (res.alert_severity === "warning") {
      showToast(`WARNING ALERT GENERATED: ${res.alert.title}`, "warning");
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    ["elecDate", "waterDate", "wasteDate"].forEach((id) => {
      document.getElementById(id).value = todayIso();
    });

    document.getElementById("elecCancelEditBtn").addEventListener("click", () => resetForm("electricity"));
    document.getElementById("waterCancelEditBtn").addEventListener("click", () => resetForm("water"));
    document.getElementById("wasteCancelEditBtn").addEventListener("click", () => resetForm("waste"));

    document.getElementById("electricityForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const editId = document.getElementById("elecEditId").value;
      const payload = {
        industry: Number(currentIndustryId()),
        reporting_date: document.getElementById("elecDate").value,
        granularity: document.getElementById("elecGranularity").value,
        consumption_kwh: Number(document.getElementById("elecKwh").value),
        bill_amount_inr: Number(document.getElementById("elecBill").value),
        operating_hours: Number(document.getElementById("elecHours").value),
        production_quantity: Number(document.getElementById("elecProd").value),
        notes: document.getElementById("elecNotes").value.trim(),
      };
      try {
        const res = await apiRequest(editId ? `/api/electricity/${editId}/` : "/api/electricity/", {
          method: editId ? "PUT" : "POST",
          body: payload,
        });
        handleAlertToast(res);
        resetForm("electricity");
        activeHistory = "electricity";
        await loadReadings("electricity");
      } catch (err) {
        showToast(err.message, "danger");
      }
    });

    document.getElementById("waterForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const editId = document.getElementById("waterEditId").value;
      const payload = {
        industry: Number(currentIndustryId()),
        reporting_date: document.getElementById("waterDate").value,
        granularity: document.getElementById("waterGranularity").value,
        consumption_litres: Number(document.getElementById("waterLitres").value),
        bill_amount_inr: Number(document.getElementById("waterBill").value),
        water_source: document.getElementById("waterSource").value,
        production_quantity: Number(document.getElementById("waterProd").value),
        notes: document.getElementById("waterNotes").value.trim(),
      };
      try {
        const res = await apiRequest(editId ? `/api/water/${editId}/` : "/api/water/", {
          method: editId ? "PUT" : "POST",
          body: payload,
        });
        handleAlertToast(res);
        resetForm("water");
        activeHistory = "water";
        await loadReadings("water");
      } catch (err) {
        showToast(err.message, "danger");
      }
    });

    document.getElementById("wasteForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const editId = document.getElementById("wasteEditId").value;
      const total = Number(document.getElementById("wasteTotal").value);
      const rec = Number(document.getElementById("wasteRecyclable").value);
      const nonRec = Number(document.getElementById("wasteNonRecyclable").value);
      const org = Number(document.getElementById("wasteOrganic").value);
      if (rec + nonRec + org > total + 0.05) {
        showToast("Recyclable + Non-recyclable + Organic waste cannot exceed Total Waste.", "danger");
        return;
      }
      const payload = {
        industry: Number(currentIndustryId()),
        reporting_date: document.getElementById("wasteDate").value,
        granularity: document.getElementById("wasteGranularity").value,
        total_waste_kg: total,
        recyclable_waste_kg: rec,
        non_recyclable_waste_kg: nonRec,
        organic_waste_kg: org,
        production_quantity: Number(document.getElementById("wasteProd").value || 0),
        notes: document.getElementById("wasteNotes").value.trim(),
      };
      try {
        const res = await apiRequest(editId ? `/api/waste/${editId}/` : "/api/waste/", {
          method: editId ? "PUT" : "POST",
          body: payload,
        });
        handleAlertToast(res);
        resetForm("waste");
        activeHistory = "waste";
        await loadReadings("waste");
      } catch (err) {
        showToast(err.message, "danger");
      }
    });

    document.querySelectorAll("#historyTabs button").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll("#historyTabs button").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        activeHistory = btn.dataset.history;
        renderHistoryTable();
      });
    });

    document.getElementById("entryIndustrySelect").addEventListener("change", () => {
      ["electricity", "water", "waste"].forEach(loadReadings);
    });

    ["electricity", "water", "waste"].forEach(loadReadings);
  });
})();
