(() => {
    const box = document.getElementById("conversation-box");
    const read = document.getElementById("chat-read");
    const status = document.getElementById("chat-status");
    const refresh = document.getElementById("chat-refresh");
    if (!box || !read || !window.fetch) return;

    let version = "";
    let timer;
    let pending = false;
    let again = false;
    let delay = 3000;
    let stopped = false;
    box.scrollTop = box.scrollHeight;

    function notice(message) {
        status.textContent = message;
        status.hidden = !message;
    }

    function schedule() {
        clearTimeout(timer);
        if (!document.hidden && !stopped) timer = setTimeout(sync, delay);
    }

    async function sync() {
        clearTimeout(timer);
        if (document.hidden || stopped) return;
        if (pending) {
            again = true;
            return;
        }
        pending = true;
        const controller = new AbortController();
        const timeout = setTimeout(() => controller.abort(), 15000);
        try {
            const url = new URL(box.dataset.updates, location.href);
            url.searchParams.set("user", box.dataset.user);
            url.searchParams.set("version", version);
            const response = await fetch(url, {cache: "no-store", signal: controller.signal});
            if (response.redirected || [401, 403, 404].includes(response.status)) {
                stopped = true;
                notice("Không thể tiếp tục cập nhật. Hãy kiểm tra phiên đăng nhập và tải lại trang.");
                return;
            }
            if (!response.ok) throw new Error("sync");
            if (response.status !== 204) {
                const data = await response.json();
                const nearEnd = box.scrollHeight - box.clientHeight - box.scrollTop < 64;
                const top = box.scrollTop;
                // Only replace server-rendered, escaped messages. Keep the composer intact.
                if (box.innerHTML.trim() !== data.html.trim()) {
                    box.innerHTML = data.html;
                    box.scrollTop = nearEnd ? box.scrollHeight : top;
                }
                document.getElementById("chat-count").textContent = data.unread;
                read.hidden = !data.unread;
                version = data.version;
            }
            delay = 3000;
            notice("");
        } catch {
            delay = Math.min(delay * 2, 30000);
            notice("Chưa cập nhật được tin nhắn. Đang thử lại…");
        } finally {
            clearTimeout(timeout);
            pending = false;
            if (again) {
                again = false;
                sync();
            } else schedule();
        }
    }

    refresh.addEventListener("click", event => {
        if (stopped || event.ctrlKey || event.metaKey || event.shiftKey) return;
        event.preventDefault();
        sync();
    });
    read.addEventListener("submit", async event => {
        event.preventDefault();
        const button = read.querySelector("button");
        if (button.disabled || stopped) return;
        button.disabled = true;
        try {
            const result = await fetch(read.action, {
                method: "POST", body: new FormData(read),
                headers: {"X-Chat-Request": "read"}, redirect: "error",
            });
            if (result.status !== 204) throw new Error("read");
            sync();
        } catch {
            notice("Không thể đánh dấu đã đọc. Vui lòng thử lại.");
        } finally {
            button.disabled = false;
        }
    });
    document.addEventListener("visibilitychange", sync);
    window.addEventListener("online", sync);
    window.addEventListener("pageshow", event => { if (event.persisted) sync(); });
    sync();
})();
