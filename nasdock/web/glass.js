/* Liquid glass. The page looks like frosted glass without this file; it adds two things:
   a light on the edges that follows the pointer (buttons too), and a lens that bends what scrolls under the top bar. */
(() => {
  const BEND = 22, STRENGTH = 80, NS = 'http://www.w3.org/2000/svg';
  const bar = document.querySelector('header.glass');

  /* Light */
  let waiting = false, last;
  addEventListener('pointermove', (e) => {
    last = e;
    if (waiting || e.pointerType === 'touch') return;
    waiting = true;
    requestAnimationFrame(() => {
      waiting = false;
      for (const pane of document.querySelectorAll('.glass, .card, button')) {
        const box = pane.getBoundingClientRect();
        if (box.bottom < -250 || box.top > innerHeight + 250) continue;
        pane.style.setProperty('--x', `${last.clientX - box.left}px`);
        pane.style.setProperty('--y', `${last.clientY - box.top}px`);
      }
    });
  }, { passive: true });

  /* Lens. Only Chromium browsers can bend what is behind an element. Others keep the plain frosted glass. */
  if (!window.chrome || !CSS.supports('backdrop-filter', 'url(#lens)')) return;

  /* A picture of how far to shift each pixel: red is sideways, green is up or down, and mid-grey is no shift. */
  function map(w, h) {
    const canvas = document.createElement('canvas'), ink = canvas.getContext('2d'), r = h / 2;
    canvas.width = w; canvas.height = h;
    const picture = ink.createImageData(w, h);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const dx = x + 0.5 - Math.min(Math.max(x + 0.5, r), w - r), dy = y + 0.5 - r;
      const far = Math.hypot(dx, dy) || 1, inside = Math.max(0, r - far);
      const pull = inside < BEND ? (1 - inside / BEND) ** 2 : 0, at = (y * w + x) * 4;
      picture.data[at] = 128 - (dx / far) * pull * 127;
      picture.data[at + 1] = 128 - (dy / far) * pull * 127;
      picture.data[at + 2] = 128;
      picture.data[at + 3] = 255;
    }
    ink.putImageData(picture, 0, 0);
    return canvas.toDataURL();
  }

  const make = (tag, attrs, ...inside) => {
    const node = document.createElementNS(NS, tag);
    for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
    node.append(...inside);
    return node;
  };
  const shift = make('feImage', { x: 0, y: 0, result: 'shift', preserveAspectRatio: 'none' });
  const lens = make('filter', { id: 'lens', x: 0, y: 0, filterUnits: 'userSpaceOnUse', primitiveUnits: 'userSpaceOnUse', 'color-interpolation-filters': 'sRGB' },
    shift, make('feDisplacementMap', { in: 'SourceGraphic', in2: 'shift', scale: STRENGTH, xChannelSelector: 'R', yChannelSelector: 'G' }));
  document.body.append(make('svg', { width: 0, height: 0, 'aria-hidden': 'true', style: 'position:absolute' }, lens));

  let size = '';
  new ResizeObserver(() => {
    const w = bar.offsetWidth, h = bar.offsetHeight;
    if (!w || size === `${w} ${h}`) return;
    size = `${w} ${h}`;
    for (const node of [lens, shift]) { node.setAttribute('width', w); node.setAttribute('height', h); }
    shift.setAttribute('href', map(w, h));
    bar.style.backdropFilter = 'blur(7px) url(#lens) saturate(1.5)';
  }).observe(bar);
})();
