(() => {
  const bell = document.querySelector("[data-notification-bell]");
  if (!bell) return;
  const dot = bell.querySelector(".idn-notification-dot");
  let previousId = null;
  let initialized = false;
  let pending = false;
  let toast = null;
  let lastCalendarRefresh = 0;

  function showToast(item) {
    if (!toast) {
      toast = document.createElement("aside");
      toast.className = "idn-notification-toast";
      toast.setAttribute("role", "status");
      toast.setAttribute("aria-live", "polite");
      const title = document.createElement("strong");
      const body = document.createElement("p");
      const link = document.createElement("a");
      link.href = bell.href;
      link.textContent = "Xem thông báo →";
      const close = document.createElement("button");
      close.type = "button";
      close.className = "idn-notification-close";
      close.textContent = "×";
      close.setAttribute("aria-label", "Đóng thông báo");
      close.addEventListener("click", () => { toast.hidden = true; });
      toast.append(title, body, link, close);
      document.body.append(toast);
    }
    toast.querySelector("strong").textContent = item.title;
    toast.querySelector("p").textContent = item.body;
    toast.hidden = false;
  }

  async function refreshCalendar() {
    const fragments = document.querySelectorAll("[data-interview-calendar-fragment]");
    if (!fragments.length) return;
    // Never replace an expanded decision form while the interviewer is filling it.
    const editing = () => Array.from(fragments).some(el => el.querySelector("details[open]"));
    if (editing()) return;
    const response = await fetch(location.href, { credentials: "same-origin", cache: "no-store" });
    if (!response.ok || response.redirected) return;
    const doc = new DOMParser().parseFromString(await response.text(), "text/html");
    if (editing()) return;
    fragments.forEach(el => {
      const replacement = doc.querySelector('[data-interview-calendar-fragment="' + el.dataset.interviewCalendarFragment + '"]');
      if (replacement) el.replaceWith(replacement);
    });
    lastCalendarRefresh = Date.now();
  }

  async function refresh() {
    if (document.hidden || pending) return;
    pending = true;
    try {
      const response = await fetch(bell.dataset.notificationStatus, {
        credentials: "same-origin", cache: "no-store", headers: { Accept: "application/json" }
      });
      if (!response.ok || response.redirected) return;
      const data = await response.json();
      const count = Number(data.unread_count) || 0;
      bell.classList.toggle("has-unread", count > 0);
      if (dot) dot.hidden = count <= 0;
      bell.setAttribute("aria-label", count ? "Thông báo, " + count + " chưa đọc" : "Thông báo");
      bell.title = count ? count + " thông báo chưa đọc" : "Thông báo";
      const item = data.latest_unread;
      const id = item ? item.id : null;
      const changed = id !== previousId;
      if (item && changed && (initialized || bell.hasAttribute("data-notification-initial"))) {
        // Only textContent is used for recipient-controlled text.
        showToast(item);
      } else if (!item && toast) {
        toast.hidden = true;
      }
      if (changed || !initialized || Date.now() - lastCalendarRefresh >= 30000) {
        await refreshCalendar();
      }
      previousId = id;
      initialized = true;
    } catch (_) {
      // Keep the last known indicator on transient network failure.
    } finally {
      pending = false;
    }
  }
  refresh();
  setInterval(refresh, 10000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });
})();
