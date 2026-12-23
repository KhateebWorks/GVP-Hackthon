// SevaSetu AI - Frontend Helpers, Theme Switcher & Multilingual AI Assistant Widget
(function () {
  const savedTheme = localStorage.getItem("sevasetu-theme");
  if (savedTheme && savedTheme !== "navy") {
    document.documentElement.setAttribute("data-theme", savedTheme);
  }
})();

document.addEventListener("DOMContentLoaded", () => {
  const themeSel = document.getElementById("theme-switcher");
  if (themeSel) {
    const cur = localStorage.getItem("sevasetu-theme") || "navy";
    themeSel.value = cur;
    themeSel.addEventListener("change", () => {
      const val = themeSel.value;
      localStorage.setItem("sevasetu-theme", val);
      if (val === "navy") {
        document.documentElement.removeAttribute("data-theme");
      } else {
        document.documentElement.setAttribute("data-theme", val);
      }
    });
  }

  const fab = document.getElementById("assistant-fab");
  const panel = document.getElementById("assistant-panel");
  const closeBtn = document.getElementById("assistant-close");
  const form = document.getElementById("assistant-form");
  const input = document.getElementById("assistant-input");
  const body = document.getElementById("assistant-body");

  if (fab && panel) {
    fab.addEventListener("click", () => panel.classList.toggle("open"));
  }
  if (closeBtn && panel) {
    closeBtn.addEventListener("click", () => panel.classList.remove("open"));
  }
  if (form && input && body) {
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const q = input.value.trim();
      if (!q) return;

      const userDiv = document.createElement("div");
      userDiv.className = "assistant-msg user";
      userDiv.textContent = q;
      body.appendChild(userDiv);
      input.value = "";
      body.scrollTop = body.scrollHeight;

      try {
        const res = await fetch("/api/v1/assistant", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            question: q,
            language: document.documentElement.lang || "en",
          }),
        });
        const data = await res.json();
        const botDiv = document.createElement("div");
        botDiv.className = "assistant-msg bot";
        botDiv.textContent = data.answer || "Sorry, I could not generate a response.";
        body.appendChild(botDiv);
        body.scrollTop = body.scrollHeight;
      } catch (_err) {
        const errDiv = document.createElement("div");
        errDiv.className = "assistant-msg bot";
        errDiv.textContent = "Unable to reach assistant right now. Rule-based validation remains active.";
        body.appendChild(errDiv);
        body.scrollTop = body.scrollHeight;
      }
    });
  }

  // Exclusive Category Filtering & Instant Search in Service Catalog
  const catSelect = document.getElementById("catalog-category-select");
  const searchInput = document.getElementById("catalog-search");
  const resetBtn = document.getElementById("catalog-reset-btn");
  const catSections = document.querySelectorAll(".category-section");
  const emptyState = document.getElementById("catalog-empty-state");

  function applyCatalogFilter() {
    if (!catSections.length) return;
    const selectedCat = (catSelect ? catSelect.value : "").trim();
    const q = (searchInput ? searchInput.value : "").trim().toLowerCase();
    let totalVisible = 0;

    catSections.forEach((sec) => {
      const secCat = sec.getAttribute("data-category");
      const matchesCat = !selectedCat || secCat === selectedCat;
      if (!matchesCat) {
        sec.style.display = "none";
        return;
      }
      const cards = sec.querySelectorAll(".service-card");
      let secVisible = 0;
      cards.forEach((card) => {
        const haystack = card.getAttribute("data-search") || "";
        const match = !q || haystack.includes(q);
        card.style.display = match ? "flex" : "none";
        if (match) secVisible += 1;
      });
      sec.style.display = secVisible > 0 ? "block" : "none";
      totalVisible += secVisible;
    });

    if (emptyState) {
      emptyState.style.display = totalVisible === 0 ? "block" : "none";
    }
  }

  if (catSelect) catSelect.addEventListener("change", applyCatalogFilter);
  if (searchInput) searchInput.addEventListener("input", applyCatalogFilter);
  if (resetBtn) {
    resetBtn.addEventListener("click", (e) => {
      if (catSections.length) {
        e.preventDefault();
        if (catSelect) catSelect.value = "";
        if (searchInput) searchInput.value = "";
        applyCatalogFilter();
        window.history.replaceState({}, "", window.location.pathname);
      }
    });
  }
});
