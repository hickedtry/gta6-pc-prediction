/* Общая навигация GTA6PC. Загружает компонент и подключает управление меню. */
(async function () {
  const root = document.getElementById("g6-navigation-root");
  const button = document.querySelector(".g6-menu-toggle");
  if (!root || !button) return;

  try {
    const response = await fetch("/components/navigation.html", { cache: "no-cache" });
    if (!response.ok) throw new Error("Navigation fragment HTTP " + response.status);
    root.innerHTML = await response.text();

    const panel = root.querySelector("#g6-menu-panel");
    const backdrop = root.querySelector(".g6-menu-backdrop");
    if (!panel || !backdrop) throw new Error("Navigation fragment is incomplete");

    const normalizePath = value => value.replace(/\/$/, "") || "/";
    const currentPath = normalizePath(window.location.pathname);
    panel.querySelectorAll("a").forEach(link => {
      const url = new URL(link.href, window.location.origin);
      if (normalizePath(url.pathname) === currentPath && !url.hash) {
        link.setAttribute("aria-current", "page");
      }
    });

    const close = () => {
      document.body.classList.remove("g6-menu-open");
      button.setAttribute("aria-expanded", "false");
      button.setAttribute("aria-label", "Открыть меню");
      panel.setAttribute("aria-hidden", "true");
    };
    const open = () => {
      document.body.classList.add("g6-menu-open");
      button.setAttribute("aria-expanded", "true");
      button.setAttribute("aria-label", "Закрыть меню");
      panel.setAttribute("aria-hidden", "false");
    };

    button.addEventListener("click", () => {
      button.getAttribute("aria-expanded") === "true" ? close() : open();
    });
    backdrop.addEventListener("click", close);
    panel.addEventListener("click", event => {
      if (event.target.closest("a")) close();
    });
    document.addEventListener("keydown", event => {
      if (event.key === "Escape") close();
    });
  } catch (error) {
    console.error("GTA6PC navigation:", error);
    button.hidden = true;
  }
})();
