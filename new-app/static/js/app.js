// SevaSetu AI - Frontend Helpers & Multilingual AI Assistant Widget
document.addEventListener("DOMContentLoaded", () => {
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
      }
    });
  }
});
