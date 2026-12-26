/* "What's more likely?": a bar and a list of chances out of 100. Used for the prediction and in the game. */
(() => {
  const element = (tag, text, cls) => {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (cls) node.className = cls;
    return node;
  };

  /* The largest chance is marked. `happened` is the place in the list of what really followed, once it is known. */
  function show(box, odds, happened) {
    // Round so the parts always add up to 100.
    const whole = odds.map(({ share }) => Math.floor(share * 100));
    odds.map(({ share }, i) => [share * 100 - whole[i], i]).sort((a, b) => b[0] - a[0])
      .slice(0, 100 - whole.reduce((a, b) => a + b, 0)).forEach(([, i]) => { whole[i]++; });
    const top = whole.indexOf(Math.max(...whole));
    const bar = element('div', undefined, 'split-bar'), list = element('ul', undefined, 'odds');
    bar.setAttribute('aria-hidden', 'true');
    bar.append(...odds.map(({ cls }, i) => {
      const part = element('span', undefined, cls);
      part.style.flexGrow = whole[i];
      return part;
    }));
    list.append(...odds.map(({ name, cls }, i) => {
      const li = element('li'), words = element('span', name);
      if (i === top) { li.className = 'top-odds'; words.append(' ', element('em', 'Most likely')); }
      if (i === happened) words.append(' ', element('em', '✓ Happened', 'happened'));
      li.append(element('span', undefined, `key ${cls}`), words, element('b', `${whole[i]} in 100`));
      return li;
    }));
    box.replaceChildren(bar, list);
  }

  window.NasdockOdds = {
    /* 0 for a rise of more than `close` percent, 2 for a fall of more than that, otherwise 1. */
    result: (moved, close) => moved > close ? 0 : moved < -close ? 2 : 1,
    /* Which of three chances is the largest. */
    top: (odds) => odds.indexOf(Math.max(...odds)),
    way: (box, odds, close, moved) => show(box, [
      { name: `▲ Up more than ${close}%`, cls: 'rose', share: odds[0] / 100 },
      { name: `● Stays within ${close}%`, cls: 'small-move', share: odds[1] / 100 },
      { name: `▼ Down more than ${close}%`, cls: 'fell', share: odds[2] / 100 },
    ], moved === undefined ? undefined : NasdockOdds.result(moved, close)),
  };
})();
