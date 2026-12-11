function initPhoneShowcase(stage) {
  const viewport = stage.querySelector('.showcase-window');
  const reel = stage.querySelector('.showcase-reel');
  const lineup = reel.firstElementChild;
  const summaries = new Map([...stage.querySelectorAll('[data-showcase-summary]')]
    .map(summary => [summary.dataset.showcaseSummary, summary]));
  const status = stage.querySelector('[data-showcase-status]');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const idleDelay = 3000;
  let active = stage.querySelector('[data-showcase-summary]:not([hidden])');
  let animation;
  let distance = 0;
  let duration = 0;
  let resumeTimer;
  let waiting = false;
  let visible = true;
  let gesture;
  let dragged = false;
  let armedLink;

  if (lineup.children.length > 1) {
    const copy = lineup.cloneNode(true);
    copy.classList.add('showcase-copy');
    copy.setAttribute('aria-hidden', 'true');
    for (const link of copy.querySelectorAll('a')) link.tabIndex = -1;
    reel.append(copy);
  }

  function syncPlayback() {
    if (!animation) return;
    const keyboardFocus = stage.querySelector(':focus-visible');
    if (waiting || gesture || keyboardFocus || !visible || document.hidden) animation.pause();
    else animation.play();
  }

  function clearDetailsHint() {
    armedLink?.removeAttribute('data-details-ready');
    armedLink = undefined;
    status.textContent = '';
  }

  function holdForPreview() {
    waiting = true;
    clearTimeout(resumeTimer);
    resumeTimer = setTimeout(() => {
      waiting = false;
      clearDetailsHint();
      syncPlayback();
    }, idleDelay);
    syncPlayback();
  }

  function setupMotion() {
    const enabled = !reduced.matches && lineup.children.length > 1 && typeof reel.animate === 'function';
    stage.toggleAttribute('data-reeling', enabled);
    const width = enabled ? lineup.offsetWidth : 0;
    if (width === distance) return;
    const phase = animation ? (animation.currentTime % duration) / duration : 0;
    animation?.cancel();
    animation = undefined;
    distance = width;
    if (!width) return;
    duration = width / 0.04;
    animation = reel.animate([
      { transform:'translateX(0)' },
      { transform:`translateX(-${width}px)` },
    ], { duration, iterations:Infinity, easing:'linear' });
    animation.currentTime = duration * phase;
    syncPlayback();
  }

  function showDetails(link) {
    const unit = link.dataset.showcaseUnit;
    const next = summaries.get(unit);
    if (active !== next) {
      active.hidden = true;
      next.hidden = false;
      active = next;
    }
    for (const link of reel.querySelectorAll('[data-showcase-unit]')) {
      if (link.dataset.showcaseUnit === unit) link.setAttribute('aria-current','true');
      else link.removeAttribute('aria-current');
    }
    clearDetailsHint();
    armedLink = link;
    armedLink.setAttribute('data-details-ready', '');
    status.textContent = `${next.querySelector('.showcase-model').textContent} selected. Select it again to open its product page.`;
    holdForPreview();
  }

  reel.addEventListener('click', event => {
    const link = event.target.closest('[data-showcase-unit]');
    if (!link || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    if (dragged && event.detail !== 0) {
      event.preventDefault();
      return;
    }
    if (armedLink?.dataset.showcaseUnit === link.dataset.showcaseUnit) return;
    event.preventDefault();
    showDetails(link);
  });
  reel.addEventListener('dragstart', event => event.preventDefault());

  stage.addEventListener('focusin', event => {
    const item = event.target.closest('[data-showcase-unit]')?.parentElement;
    if (animation && item && lineup.contains(item) && event.target.matches(':focus-visible')) {
      const display = viewport.getBoundingClientRect();
      const bounds = item.getBoundingClientRect();
      if (bounds.left < display.left || bounds.right > display.right) {
        const offset = item.offsetLeft + (item.offsetWidth - viewport.clientWidth) / 2;
        animation.currentTime = Math.max(0, offset) * duration / distance;
      }
    }
    syncPlayback();
  });
  stage.addEventListener('focusout', () => queueMicrotask(syncPlayback));
  stage.addEventListener('pointermove', event => {
    if (waiting && event.target.closest('[data-showcase-summary]')) holdForPreview();
  });

  viewport.addEventListener('pointerdown', event => {
    if (!event.isPrimary || event.button !== 0) return;
    dragged = false;
    if (!animation) return;
    gesture = { id:event.pointerId, x:event.clientX, y:event.clientY, time:animation.currentTime };
    syncPlayback();
  });
  viewport.addEventListener('pointermove', event => {
    if (!animation || gesture?.id !== event.pointerId) return;
    const dx = event.clientX - gesture.x;
    if (!dragged) {
      if (Math.abs(dx) < 8 || Math.abs(dx) < Math.abs(event.clientY - gesture.y)) return;
      dragged = true;
      clearDetailsHint();
      viewport.setPointerCapture(event.pointerId);
      stage.setAttribute('data-dragging','');
    }
    const time = (gesture.time - dx * duration / distance) % duration;
    animation.currentTime = (time + duration) % duration;
  });
  const endGesture = event => {
    if (gesture?.id !== event.pointerId) return;
    gesture = undefined;
    stage.removeAttribute('data-dragging');
    if (dragged) holdForPreview();
    else syncPlayback();
  };
  window.addEventListener('pointerup', endGesture);
  window.addEventListener('pointercancel', endGesture);
  viewport.addEventListener('lostpointercapture', endGesture);

  reduced.addEventListener('change', setupMotion);
  document.addEventListener('visibilitychange', syncPlayback);
  if ('IntersectionObserver' in window) {
    new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      syncPlayback();
    }).observe(viewport);
  }
  if ('ResizeObserver' in window) new ResizeObserver(setupMotion).observe(viewport);
  setupMotion();
}

const showcase = document.querySelector('[data-phone-showcase]');
if (showcase) initPhoneShowcase(showcase);
