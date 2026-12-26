/* A small chart of three-day moves against their likely ranges, in SVG. Used for the track record and the game. */
(() => {
  const NS = 'http://www.w3.org/2000/svg';
  const add = (parent, tag, attrs, text) => {
    const node = document.createElementNS(NS, tag);
    for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
    if (text !== undefined) node.textContent = text;
    parent.append(node);
    return node;
  };

  function steps(low, high, count) {
    const raw = (high - low) / count, power = 10 ** Math.floor(Math.log10(raw));
    const step = [1, 2, 5, 10].map((n) => n * power).find((n) => n >= raw);
    const marks = [];
    for (let n = Math.ceil(low / step); n * step <= high; n++) marks.push(n * step);
    return marks;
  }

  /* rows: [{ label?, up?, down?, moved?, missed? }], one slot each. A row with no `moved` has no answer yet.
     next: { moved? } adds a highlighted space on the right for the move being guessed. It shows a question mark until it is known. */
  function draw(box, { rows, describe, next }) {
    box.replaceChildren();
    const w = box.clientWidth, h = box.clientHeight, left = 50, right = next ? 72 : 8, top = next ? 26 : 10, bottom = rows[0].label ? 28 : 10;
    if (!w) return;
    const svg = add(box, 'svg', { viewBox: `0 0 ${w} ${h}`, 'aria-hidden': 'true' });
    const all = [...rows, next ?? {}].flatMap((r) => [r.up, r.down, r.moved, 0]).filter((v) => v !== undefined);
    let low = Math.min(...all), high = Math.max(...all);
    const pad = (high - low) * 0.06 || 1;
    low -= pad; high += pad;
    const slot = (w - left - right) / rows.length, x = (i) => left + (i + 0.5) * slot;
    const y = (v) => top + ((high - v) / (high - low)) * (h - top - bottom);
    if (rows[0].up !== undefined) {
      const path = (key) => rows.map((r, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(r[key]).toFixed(1)}`).join('');
      const back = rows.map((r, i) => `L${x(i).toFixed(1)},${y(r.down).toFixed(1)}`).reverse().join('');
      add(svg, 'path', { class: 'area', d: `${path('up')}${back}Z` });
      add(svg, 'path', { class: 'edge', d: path('up') });
      add(svg, 'path', { class: 'edge', d: path('down') });
    }
    for (const mark of steps(low, high, 4)) {
      add(svg, 'line', { class: mark ? 'grid' : 'zero', x1: left, x2: w - right, y1: y(mark), y2: y(mark) });
      add(svg, 'text', { x: left - 8, y: y(mark) + 4, 'text-anchor': 'end' }, `${mark > 0 ? '+' : mark < 0 ? '−' : ''}${Math.abs(+mark.toFixed(1))}%`);
    }
    const wide = Math.max(1, Math.min(14, slot - 2));
    rows.forEach((r, i) => {
      if (r.moved === undefined) return;
      const from = Math.min(y(0), y(r.moved));
      add(svg, 'rect', { class: `bar ${r.moved >= 0 ? 'rise' : 'fall'}`, x: x(i) - wide / 2, y: from, width: wide, height: Math.max(1, Math.abs(y(r.moved) - y(0))), rx: Math.min(3, wide / 3) });
    });
    if (next) {
      const wideNext = 60, middle = w - wideNext / 2 - 2, known = next.moved !== undefined, up = next.moved >= 0;
      add(svg, 'rect', { class: 'next', x: middle - wideNext / 2, y: 1, width: wideNext, height: h - 2, rx: 14 });
      add(svg, 'text', { x: middle, y: 18, 'text-anchor': 'middle' }, 'Next');
      add(svg, 'line', { class: 'zero', x1: middle - wideNext / 2, x2: middle + wideNext / 2, y1: y(0), y2: y(0) });
      if (known) {
        // The number sits on the other side of the zero line, so it can be read however small or large the bar is.
        const tall = Math.max(5, Math.abs(y(next.moved) - y(0))), size = Math.abs(next.moved).toFixed(1);
        add(svg, 'rect', { class: `bar ${up ? 'rise' : 'fall'}`, x: middle - 13, y: up ? y(0) - tall : y(0), width: 26, height: tall, rx: 3 });
        add(svg, 'text', { class: 'answer-size', x: middle, y: up ? y(0) + 17 : y(0) - 8, 'text-anchor': 'middle' }, `${size === '0.0' ? '' : up ? '+' : '−'}${size}%`);
      } else add(svg, 'text', { class: 'question', x: middle, y: y(0) - 10, 'text-anchor': 'middle' }, '?');
    }
    rows.forEach((r, i) => { if (r.missed) add(svg, 'circle', { class: 'dot', r: rows.length > 200 ? 3 : 4.5, cx: x(i), cy: y(r.moved) }); });
    const labels = Math.max(2, Math.min(5, Math.floor(w / 130)));
    if (rows[0].label) for (let n = 0; n < labels; n++) {
      const i = Math.round((n / (labels - 1)) * (rows.length - 1));
      add(svg, 'text', { x: n === 0 ? left : n === labels - 1 ? w - right : x(i), y: h - 6, 'text-anchor': n === 0 ? 'start' : n === labels - 1 ? 'end' : 'middle' }, rows[i].label);
    }
    if (!describe) return;

    const cross = add(svg, 'line', { class: 'cross', y1: top, y2: h - bottom });
    const tip = document.createElement('div');
    tip.className = 'tip';
    tip.setAttribute('role', 'status');
    box.append(tip);
    let at = rows.length - 1;
    const hide = (yes) => { for (const node of [cross, tip]) node.style.display = yes ? 'none' : ''; };
    const show = (i) => {
      at = Math.max(0, Math.min(rows.length - 1, i));
      hide(false);
      cross.setAttribute('x1', x(at)); cross.setAttribute('x2', x(at));
      tip.replaceChildren(...describe(rows[at]));
      const width = tip.offsetWidth, side = x(at) + 14;
      tip.style.left = `${Math.max(0, side + width > w ? x(at) - width - 14 : side)}px`;
    };
    hide(true);
    box.onpointermove = box.onpointerdown = (e) => show(Math.floor((e.clientX - box.getBoundingClientRect().left - left) / slot));
    box.onpointerleave = box.onblur = () => hide(true);
    box.onfocus = () => { if (box.matches(':focus-visible')) show(at); };
    box.onkeydown = (e) => {
      const move = { ArrowLeft: -1, ArrowRight: 1, Home: -rows.length, End: rows.length }[e.key];
      if (move) { e.preventDefault(); show(at + move); }
    };
  }

  window.NasdockChart = { draw };
})();
