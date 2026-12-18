(() => {
  const root = document.querySelector('[data-job-carousel]');
  if (!root) return;
  const slides = Array.from(root.querySelectorAll('[data-slide]'));
  if (slides.length < 2) return;
  const dots = Array.from(root.querySelectorAll('[data-dot]'));
  const pause = root.querySelector('[data-pause]');
  let index = 0, timer, paused = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  let hovered = false, focused = false;
  function show(next) {
    index = (next + slides.length) % slides.length;
    slides.forEach((slide, i) => { slide.hidden = i !== index; });
    dots.forEach((dot, i) => {
      if (i === index) dot.setAttribute('aria-current', 'true');
      else dot.removeAttribute('aria-current');
    });
  }
  function schedule() {
    clearInterval(timer);
    if (!paused && !hovered && !focused && !document.hidden)
      timer = setInterval(() => show(index + 1), 5000);
  }
  function updatePause() {
    pause.textContent = paused ? '▶' : 'Ⅱ';
    pause.setAttribute('aria-pressed', String(paused));
    pause.setAttribute('aria-label', paused ? 'Bật tự động chuyển tin' : 'Tạm dừng tự động chuyển tin');
  }
  root.querySelector('[data-prev]').addEventListener('click', () => { show(index - 1); schedule(); });
  root.querySelector('[data-next]').addEventListener('click', () => { show(index + 1); schedule(); });
  dots.forEach((dot, i) => dot.addEventListener('click', () => { show(i); schedule(); }));
  pause.addEventListener('click', () => { paused = !paused; updatePause(); schedule(); });
  root.addEventListener('mouseenter', () => { hovered = true; schedule(); });
  root.addEventListener('mouseleave', () => { hovered = false; schedule(); });
  root.addEventListener('focusin', () => { focused = true; schedule(); });
  root.addEventListener('focusout', e => { if (!root.contains(e.relatedTarget)) { focused = false; schedule(); } });
  document.addEventListener('visibilitychange', schedule);
  root.querySelector('[data-carousel-controls]').hidden = false;
  root.querySelector('[data-carousel-dots]').hidden = false;
  updatePause(); schedule();
})();
