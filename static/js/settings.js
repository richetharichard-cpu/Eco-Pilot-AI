/* Settings page: Industry info, configurable thresholds, user profile, data management */

(function () {
  const { apiRequest, showToast, getSelectedIndustryId } = window.EcoPilot;

  async function loadSettings() {
    const iid = getSelectedIndustryId();
    try {
      const [indData, profData] = await Promise.all([
        apiRequest(`/api/settings/industry/?industry_id=${encodeURIComponent(iid)}`),
        apiRequest("/api/settings/profile/"),
      ]);

      const ind = indData.industry;
      const th = indData.thresholds;
      document.getElementById("setIndName").value = ind.name;
      document.getElementById("setIndCategory").value = ind.category;
      document.getElementById("setIndLocation").value = ind.location;
      document.getElementById("setIndUnitLabel").value = ind.production_unit_label;

      document.getElementById("setElecThresh").value = th.electricity_daily_kwh;
      document.getElementById("setWaterThresh").value = th.water_daily_litres;
      document.getElementById("setWasteThresh").value = th.waste_daily_kg;
      document.getElementById("setWarnPct").value = th.warning_excess_pct;
      document.getElementById("setCritPct").value = th.critical_excess_pct;
      document.getElementById("setTargetRec").value = th.target_recycling_pct;
      document.getElementById("setElecRate").value = th.electricity_rate_inr_per_kwh;
      document.getElementById("setWaterRate").value = th.water_rate_inr_per_kl;
      document.getElementById("setWasteRate").value = th.waste_disposal_inr_per_kg;

      document.getElementById("profFirst").value = profData.first_name || "";
      document.getElementById("profLast").value = profData.last_name || "";
      document.getElementById("profEmail").value = profData.email || "";
      document.getElementById("profDesig").value = profData.designation || "";
      document.getElementById("profPhone").value = profData.phone || "";
      document.getElementById("profEmailAlerts").checked = Boolean(profData.email_alerts_enabled);
    } catch (err) {
      showToast(err.message, "danger");
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("industrySettingsForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const iid = getSelectedIndustryId();
      const payload = {
        industry: {
          name: document.getElementById("setIndName").value.trim(),
          category: document.getElementById("setIndCategory").value,
          location: document.getElementById("setIndLocation").value.trim(),
          production_unit_label: document.getElementById("setIndUnitLabel").value.trim() || "units",
        },
        thresholds: {
          electricity_daily_kwh: Number(document.getElementById("setElecThresh").value),
          water_daily_litres: Number(document.getElementById("setWaterThresh").value),
          waste_daily_kg: Number(document.getElementById("setWasteThresh").value),
          warning_excess_pct: Number(document.getElementById("setWarnPct").value),
          critical_excess_pct: Number(document.getElementById("setCritPct").value),
          target_recycling_pct: Number(document.getElementById("setTargetRec").value),
          electricity_rate_inr_per_kwh: Number(document.getElementById("setElecRate").value),
          water_rate_inr_per_kl: Number(document.getElementById("setWaterRate").value),
          waste_disposal_inr_per_kg: Number(document.getElementById("setWasteRate").value),
        },
      };
      try {
        const res = await apiRequest(`/api/settings/industry/?industry_id=${encodeURIComponent(iid)}`, {
          method: "PUT",
          body: payload,
        });
        showToast(res.message, "success");
      } catch (err) {
        showToast(err.message, "danger");
      }
    });

    document.getElementById("userSettingsForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const payload = {
        first_name: document.getElementById("profFirst").value.trim(),
        last_name: document.getElementById("profLast").value.trim(),
        email: document.getElementById("profEmail").value.trim(),
        designation: document.getElementById("profDesig").value.trim(),
        phone: document.getElementById("profPhone").value.trim(),
        email_alerts_enabled: document.getElementById("profEmailAlerts").checked,
      };
      try {
        const res = await apiRequest("/api/settings/profile/", { method: "PUT", body: payload });
        showToast(res.message, "success");
      } catch (err) {
        showToast(err.message, "danger");
      }
    });

    document.getElementById("reloadDemoBtn").addEventListener("click", async () => {
      if (!confirm("Reset and reload the 45-day simulated Indian SME demonstration dataset?")) return;
      try {
        const res = await apiRequest("/api/settings/data-management/", {
          method: "POST",
          body: { action: "reload_demo" },
        });
        showToast(res.message, "success");
        setTimeout(() => window.location.reload(), 900);
      } catch (err) {
        showToast(err.message, "danger");
      }
    });

    document.getElementById("clearCustomBtn").addEventListener("click", async () => {
      if (!confirm("Delete all manually entered (non-simulated) readings for the active unit?")) return;
      const iid = getSelectedIndustryId();
      try {
        const res = await apiRequest(`/api/settings/data-management/?industry_id=${encodeURIComponent(iid)}`, {
          method: "POST",
          body: { action: "clear_custom_entries", industry: Number(iid) },
        });
        showToast(res.message, "info");
      } catch (err) {
        showToast(err.message, "danger");
      }
    });

    loadSettings();
  });
})();
