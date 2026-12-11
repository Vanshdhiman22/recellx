(() => {
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const logo = document.querySelector('.neon-wordmark');
  logo?.addEventListener('pointermove', event => {
    if (event.pointerType !== 'mouse' || reduced.matches) return;
    const rect = logo.getBoundingClientRect();
    logo.style.setProperty('--neon-x', `${event.clientX - rect.left}px`);
  }, { passive: true });
  logo?.addEventListener('pointerleave', () => logo.style.removeProperty('--neon-x'));

  function initGallery(feature, nextModel) {
    const frame = feature?.querySelector('.unit-photo, .main-photo');
    const choices = [...(feature?.querySelectorAll('button[data-image]') || [])];
    if (!frame) return () => {};
    const focusScope = feature.closest("[data-featured-models]") || feature;

    const rail = feature.querySelector('.featured-rail');
    const phone = frame.querySelector('img');
    const caption = feature.querySelector('[data-current-photo-caption]');
    const autoplay = feature.hasAttribute('data-autoplay');
    frame.classList.add('photo-depth-frame');
    const available = new Map();
    let index = 0;
    let visible = !('IntersectionObserver' in window);
    let hovered = false;
    let timeout;
    let change = 0;
    let transition;
    let outgoing;
    let touchStart;
    let orbitStep = 0;
    const orbit = rail?.classList.contains('photo-orbit');

    function positionOrbit() {
      if (!orbit) return;
      for (const [i, choice] of choices.entries()) {
        choice.style.offsetDistance = `${25 + (i - orbitStep) * 100 / choices.length}%`;
      }
    }

    function schedule() {
      clearTimeout(timeout);
      const focused = focusScope.contains(document.activeElement);
      const running = autoplay && !feature.hidden && !reduced.matches && visible && !document.hidden && !hovered && !focused;
      if (running) {
        timeout = setTimeout(() => {
          if (nextModel && index >= choices.length - 1) nextModel();
          else if (choices.length > 1) select(index + 1, 1);
        }, 4200);
      }
    }

    function clearTransition() {
      transition?.cancel();
      outgoing?.remove();
      transition = outgoing = null;
    }

    async function select(target, direction) {
      const request = ++change;
      const next = (target + choices.length) % choices.length;
      clearTimeout(timeout);
      if (next === index) {
        schedule();
        return;
      }
      try {
        const src = choices[next].dataset.image;
        if (!available.has(src)) {
          const image = new Image();
          image.src = src;
          available.set(src, image);
        }
        await available.get(src).decode();
      } catch {
        if (request === change) schedule();
        return;
      }
      if (request !== change) return;
      clearTransition();
      const data = choices[next].dataset;
      const slide = !reduced.matches && Element.prototype.animate;
      if (slide) {
        outgoing = phone.cloneNode();
        outgoing.removeAttribute('id');
        outgoing.alt = '';
        outgoing.setAttribute('aria-hidden', 'true');
        outgoing.classList.add('phone-outgoing');
        frame.insertBefore(outgoing, phone);
        outgoing.animate(
          [{ transform: 'translateX(0)', opacity: 1 },
           { transform: `translateX(${-direction * 70}%) translateZ(-130px) rotateY(${direction * 17}deg)`, opacity: 0 }],
          { duration: 520, easing: 'cubic-bezier(.23,1,.32,1)', fill: 'forwards' },
        );
      }
      choices[index].setAttribute('aria-pressed', 'false');
      choices[next].setAttribute('aria-pressed', 'true');
      const distance = direction > 0
        ? (next - index + choices.length) % choices.length
        : -((index - next + choices.length) % choices.length);
      orbitStep += distance;
      index = next;
      positionOrbit();
      phone.src = data.image;
      phone.dataset.crop = data.crop;
      phone.alt = choices[next].getAttribute('aria-label');
      if (caption) caption.textContent = phone.alt;
      if (slide) {
        transition = phone.animate(
          [{ transform: `translateX(${direction * 65}%) translateZ(-130px) rotateY(${-direction * 17}deg)`, opacity: .5 },
           { transform: 'translateX(0)', opacity: 1 }],
          { duration: 520, easing: 'cubic-bezier(.23,1,.32,1)' },
        );
        transition.onfinish = clearTransition;
      }
      schedule();
    }

    positionOrbit();
    if (rail) rail.hidden = false;
    choices.forEach((choice, i) => choice.addEventListener('click', () => select(i, i > index ? 1 : -1)));
    for (const arrow of feature.querySelectorAll('[data-photo-step]')) {
      const step = Number(arrow.dataset.photoStep);
      arrow.hidden = false;
      arrow.addEventListener('click', () => select(index + step, step));
    }
    feature.addEventListener('pointerenter', event => {
      if (event.pointerType === 'mouse') {
        hovered = true;
        schedule();
      }
    });
    feature.addEventListener('pointerleave', () => {
      hovered = false;
      schedule();
    });
    focusScope.addEventListener('focusin', schedule);
    focusScope.addEventListener('focusout', () => queueMicrotask(schedule));
    frame.addEventListener('touchstart', event => {
      const touch = event.touches[0];
      touchStart = event.touches.length === 1 ? { x: touch.clientX, y: touch.clientY } : null;
    }, { passive: true });
    frame.addEventListener('touchcancel', () => { touchStart = null; });
    frame.addEventListener('touchend', event => {
      if (!touchStart) return;
      const touch = event.changedTouches[0];
      const dx = touch.clientX - touchStart.x;
      const dy = touch.clientY - touchStart.y;
      touchStart = null;
      if (Math.abs(dx) > 40 && Math.abs(dx) > 1.4 * Math.abs(dy)) {
        const direction = dx < 0 ? 1 : -1;
        select(index + direction, direction);
      }
    }, { passive: true });
    document.addEventListener('visibilitychange', schedule);
    reduced.addEventListener('change', () => {
      if (reduced.matches) clearTransition();
      schedule();
    });
    if ('IntersectionObserver' in window) {
      const observer = new IntersectionObserver(([entry]) => {
        visible = entry.isIntersecting;
        schedule();
      }, { threshold: .25 });
      observer.observe(frame);
    }
    schedule();
    return (reset = false) => {
      if (feature.hidden) {
        ++change;
        clearTransition();
      }
      if (reset && index > 0) select(0, 1);
      else schedule();
    };
  }

  const showcases = [...document.querySelectorAll('[data-featured-unit]')];
  if (!showcases.length) {
    document.querySelectorAll('[data-depth-gallery]').forEach(gallery => initGallery(gallery));
    return;
  }

  const modelLinks = [...document.querySelectorAll('[data-featured-model]')];
  let active = Math.max(0, showcases.findIndex(showcase => !showcase.hidden));
  const galleries = showcases.map(showcase => initGallery(showcase, showcases.length > 1
    ? () => switchModel((active + 1) % showcases.length, true)
    : undefined));

  function switchModel(next, fromAutoplay = false) {
    if (next === active) return;
    showcases[active].hidden = true;
    galleries[active]();
    modelLinks[active]?.removeAttribute('aria-current');
    active = next;
    const showcase = showcases[active];
    showcase.hidden = false;
    modelLinks[active]?.setAttribute('aria-current', 'true');
    galleries[active](fromAutoplay);
    if (!reduced.matches) {
      showcase.animate?.(
        [{ opacity: .55, transform: 'translateX(12px)' }, { opacity: 1, transform: 'none' }],
        { duration: 260, easing: 'cubic-bezier(.23,1,.32,1)' },
      );
    }
  }

  modelLinks.forEach((link, i) => link.addEventListener('click', event => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    switchModel(i);
  }));
})();
