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
            let deferred = false;
            if (response.status !== 204) {
                const data = await response.json();
                const nearEnd = box.scrollHeight - box.clientHeight - box.scrollTop < 64;
                const top = box.scrollTop;
                // Only replace server-rendered, escaped messages. Keep the composer intact.
                // Do not replace an open editor or confirmation while the user acts.
                // Keep the old version so the next poll retries after it is closed.
                if (!box.querySelector("details[data-chat-actions][open]")) {
                    if (box.innerHTML.trim() !== data.html.trim()) {
                        box.innerHTML = data.html;
                        box.scrollTop = nearEnd ? box.scrollHeight : top;
                    }
                    version = data.version;
                } else {
                    deferred = true;
                }
                document.getElementById("chat-count").textContent = data.unread;
                read.hidden = !data.unread;
            }
            delay = 3000;
            notice(deferred ? "Đóng mục chỉnh sửa hoặc thu hồi để xem tin nhắn mới." : "");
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
    box.addEventListener("submit", async event => {
        const form = event.target;
        if (!form.matches("form[data-chat-mutation]")) return;
        event.preventDefault();
        const button = form.querySelector("button[type=submit]");
        const error = form.querySelector("[data-mutation-error]");
        if (button.disabled) return;
        button.disabled = true;
        error.hidden = true;
        try {
            const result = await fetch(form.action, {
                method: "POST", body: new FormData(form),
                headers: {"X-Chat-Request": "mutate"}, redirect: "error",
            });
            if (result.status === 400) {
                const data = await result.json();
                error.textContent = data.error;
                error.hidden = false;
                return;
            }
            if (result.status !== 204) throw new Error("mutation");
            form.closest("details").open = false;
            version = "";
            sync();
        } catch {
            error.textContent = "Không thể cập nhật tin nhắn. Vui lòng thử lại hoặc tải lại trang.";
            error.hidden = false;
        } finally {
            button.disabled = false;
        }
    });
    document.addEventListener("visibilitychange", sync);
    window.addEventListener("online", sync);
    window.addEventListener("pageshow", event => { if (event.persisted) sync(); });
    sync();
})();

(() => {
    const form = document.getElementById("chat-compose");
    const body = document.getElementById("id_body");
    const file = document.getElementById("id_attachment");
    const clear = document.getElementById("chat-clear-file");
    if (!form || !body || !file) return;
    let composing = false, submitting = false;
    const hasContent = () => Boolean(body.value.trim() || file.files.length);
    body.addEventListener("compositionstart", () => { composing = true; });
    body.addEventListener("compositionend", () => { composing = false; });
    body.addEventListener("keydown", event => {
        if (event.key !== "Enter" || event.shiftKey || event.ctrlKey || event.altKey ||
            event.metaKey || event.isComposing || event.keyCode === 229 || composing) return;
        event.preventDefault();
        if (!submitting && hasContent()) form.requestSubmit();
    });
    form.addEventListener("submit", event => {
        if (submitting || !hasContent()) {
            event.preventDefault();
            return;
        }
        submitting = true;
    });
    if (clear) {
        const updateClear = () => { clear.hidden = !file.files.length; };
        file.addEventListener("change", updateClear);
        clear.addEventListener("click", () => { file.value = ""; updateClear(); });
        updateClear();
    }
    window.addEventListener("pageshow", () => { submitting = false; });
})();
