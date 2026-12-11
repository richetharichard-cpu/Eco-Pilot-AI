/* AI Sustainability Advisor & Chat script */

(function () {
  const { apiRequest, showToast, escapeHtml, getSelectedIndustryId } = window.EcoPilot;

  async function loadRecommendations() {
    const iid = getSelectedIndustryId();
    try {
      const recs = await apiRequest(`/api/advisor/recommendations/?industry_id=${encodeURIComponent(iid)}`);
      renderRecommendations(recs);
    } catch (err) {
      showToast(err.message, "danger");
    }
  }

  function renderRecommendations(recs) {
    const grid = document.getElementById("advisorCardsGrid");
    grid.innerHTML = recs
      .map((r) => {
        const isHigh = r.deviation_pct >= 25;
        const isWarn = r.deviation_pct >= 10 && r.deviation_pct < 25;
        const badgeClass = isHigh ? "status-critical" : isWarn ? "status-warning" : "status-normal";
        const reasons = (r.possible_reasons || []).map((x) => `<li>${escapeHtml(x)}</li>`).join("");
        const actions = (r.recommended_actions || []).map((x) => `<li>${escapeHtml(x)}</li>`).join("");

        return `
          <div class="col-lg-4">
            <div class="eco-card h-100 d-flex flex-column">
              <div class="eco-card-header">
                <div>
                  <span class="small text-muted text-uppercase fw-semibold">${escapeHtml(r.resource_type)}</span>
                  <h3 class="eco-card-title">Diagnostic Brief</h3>
                </div>
                <span class="status-pill ${badgeClass}">${r.deviation_pct > 0 ? "+" : ""}${r.deviation_pct}%</span>
              </div>
              <div class="eco-card-body small d-flex flex-column gap-2 flex-grow-1">
                <div>
                  <div class="text-uppercase fw-bold text-muted" style="font-size:0.7rem;">Issue Detected</div>
                  <div class="fw-semibold text-dark">${escapeHtml(r.issue_detected)}</div>
                </div>
                <div>
                  <div class="text-uppercase fw-bold text-muted" style="font-size:0.7rem;">AI Analysis</div>
                  <div class="text-secondary">${escapeHtml(r.ai_analysis)}</div>
                </div>
                <div>
                  <div class="text-uppercase fw-bold text-muted" style="font-size:0.7rem;">Possible Reasons</div>
                  <ul class="mb-0 ps-3 text-secondary">${reasons}</ul>
                </div>
                <div>
                  <div class="text-uppercase fw-bold text-muted" style="font-size:0.7rem;">Recommended Actions</div>
                  <ol class="mb-0 ps-3 text-dark">${actions}</ol>
                </div>
                <div class="mt-auto p-2 rounded border" style="background:var(--eco-soft-green); border-color:var(--eco-mint-border)!important;">
                  <div class="text-uppercase fw-bold" style="font-size:0.68rem; color:var(--eco-forest);">Potential Impact</div>
                  <div class="text-dark fw-medium">${escapeHtml(r.potential_impact)}</div>
                </div>
              </div>
            </div>
          </div>`;
      })
      .join("");
  }

  async function loadChatHistory() {
    const iid = getSelectedIndustryId();
    try {
      const msgs = await apiRequest(`/api/advisor/chat/?industry_id=${encodeURIComponent(iid)}`);
      renderChatMessages(msgs);
    } catch (err) {
      showToast(err.message, "danger");
    }
  }

  function renderChatMessages(msgs) {
    const box = document.getElementById("chatMessagesBox");
    if (!msgs.length) {
      box.innerHTML = `<div class="text-center text-muted small py-4">Ask a question above or below to analyze this industry's stored records.</div>`;
      return;
    }
    box.innerHTML = msgs
      .map(
        (m) => `
        <div class="chat-bubble ${m.role === "user" ? "user" : "assistant"}">
          ${escapeHtml(m.message)}
        </div>`
      )
      .join("");
    box.scrollTop = box.scrollHeight;
  }

  async function sendQuestion(text) {
    const iid = getSelectedIndustryId();
    const input = document.getElementById("chatInput");
    const btn = document.getElementById("chatSendBtn");
    const box = document.getElementById("chatMessagesBox");

    btn.disabled = true;
    input.value = "";

    const tempUser = document.createElement("div");
    tempUser.className = "chat-bubble user";
    tempUser.textContent = text;
    box.appendChild(tempUser);
    box.scrollTop = box.scrollHeight;

    try {
      await apiRequest(`/api/advisor/chat/?industry_id=${encodeURIComponent(iid)}`, {
        method: "POST",
        body: { industry: Number(iid), message: text },
      });
      await loadChatHistory();
    } catch (err) {
      showToast(err.message, "danger");
    } finally {
      btn.disabled = false;
      input.focus();
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("regenerateRecsBtn").addEventListener("click", async () => {
      const iid = getSelectedIndustryId();
      try {
        const recs = await apiRequest(`/api/advisor/recommendations/?industry_id=${encodeURIComponent(iid)}`, {
          method: "POST",
        });
        renderRecommendations(recs);
        showToast("Recommendations regenerated from latest stored records.", "success");
      } catch (err) {
        showToast(err.message, "danger");
      }
    });

    document.getElementById("advisorChatForm").addEventListener("submit", (e) => {
      e.preventDefault();
      const text = document.getElementById("chatInput").value.trim();
      if (text) sendQuestion(text);
    });

    document.querySelectorAll(".quick-q-btn").forEach((btn) => {
      btn.addEventListener("click", () => sendQuestion(btn.textContent.trim()));
    });

    loadRecommendations();
    loadChatHistory();
  });
})();
