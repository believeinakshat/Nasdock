(() => {
  const $ = (id) => document.getElementById(id);
  const RANGES = [['3 months', 63], ['1 year', 252], ['Everything', Infinity]];
  const POPULAR = ['AAPL', 'NVDA', 'TSLA', 'MSFT', 'AMZN', 'SPY'];
  const LARGEST = 1e12;
  const percent = (v, digits = 1) => `${Math.abs(v).toFixed(digits)}%`;
  const signed = (v) => `${v >= 0 ? '+' : '−'}${percent(v)}`;
  const date = (d, options = { day: 'numeric', month: 'short', year: 'numeric' }) => new Date(`${d}T12:00`).toLocaleDateString('en-GB', options);
  let data, symbol, days = RANGES[0][1], matches = [], active = -1;

  function element(tag, text, cls) {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (cls) node.className = cls;
    return node;
  }

  function table(box, head, body) {
    const line = (cells, tag) => { const tr = element('tr'); cells.forEach((c, i) => { const cell = element(i ? tag : 'th', c); if (cell.tagName === 'TH') cell.scope = tag === 'th' ? 'col' : 'row'; tr.append(cell); }); return tr; };
    const top = element('thead'), rest = element('tbody');
    top.append(line(head, 'th'));
    rest.append(...body.map((row) => line(row, 'td')));
    box.replaceChildren(top, rest);
  }

  function chips(box, items, isChosen, choose) {
    box.replaceChildren(...items.map(([label, value]) => {
      const button = element('button', label);
      button.type = 'button';
      button.setAttribute('aria-pressed', isChosen(value));
      button.onclick = () => choose(value);
      return button;
    }));
  }

  /* The last stock and amount are kept in this browser only, so a returning visitor doesn't have to enter them again. */
  const remember = (name, value) => { try { localStorage.setItem(`nasdock-${name}`, value); } catch { /* storage blocked */ } };
  const remembered = (name) => { try { return localStorage.getItem(`nasdock-${name}`); } catch { return null; } };

  /* Search */
  function closeList() {
    $('matches').hidden = true;
    $('search').setAttribute('aria-expanded', 'false');
    $('search').removeAttribute('aria-activedescendant');
    active = -1;
  }

  function mark(i) {
    active = i;
    [...$('matches').children].forEach((li, n) => li.setAttribute('aria-selected', n === i));
    const li = $('matches').children[i];
    if (li) { $('search').setAttribute('aria-activedescendant', li.id); li.scrollIntoView({ block: 'nearest' }); }
  }

  function find(text) {
    const plain = (s) => s.toLowerCase().replace(/[^a-z0-9& ]/g, ''), want = plain(text).trim();
    const rank = ([s, { name }]) => {
      const n = plain(name), code = plain(s);
      return code === want ? 0 : n.startsWith(want) ? 1 : code.startsWith(want) ? 2 : n.split(' ').some((word) => word.startsWith(want)) ? 3 : n.includes(want) ? 4 : 9;
    };
    return Object.entries(data.stocks).map((entry) => [rank(entry), entry]).filter(([r]) => r < 9)
      .sort((a, b) => a[0] - b[0] || a[1][1].name.localeCompare(b[1][1].name)).map(([, [s]]) => s);
  }

  function openList(text) {
    matches = find(text);
    $('matches').replaceChildren(...matches.map((s, i) => {
      const li = element('li');
      li.id = `match-${i}`;
      li.setAttribute('role', 'option');
      li.append(element('span', data.stocks[s].name), element('small', data.sample ? '' : s));
      li.onpointerdown = (e) => e.preventDefault();
      li.onclick = () => choose(s);
      return li;
    }));
    if (!matches.length) {
      const none = element('li', data.sample ? `No "${text.trim()}" here. This sample has ${Object.keys(data.stocks).length} made-up companies.` : `No "${text.trim()}" here yet. Nasdock covers ${Object.keys(data.stocks).length} big US stocks.`, 'none');
      none.setAttribute('role', 'option');
      none.setAttribute('aria-disabled', 'true');
      $('matches').append(none);
    }
    $('matches').hidden = false;
    $('search').setAttribute('aria-expanded', 'true');
    if (matches.length && text.trim()) mark(0); else active = -1;
  }

  function setUpSearch() {
    const box = $('search');
    box.onfocus = () => { box.select(); openList(''); };
    box.onclick = () => { if ($('matches').hidden) openList(''); };
    box.oninput = () => openList(box.value);
    box.onblur = () => { closeList(); box.value = data.stocks[symbol].name; };
    box.onkeydown = (e) => {
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        e.preventDefault();
        if ($('matches').hidden) openList('');
        if (matches.length) mark((active + (e.key === 'ArrowDown' ? 1 : -1) + matches.length) % matches.length);
      } else if (e.key === 'Enter' && matches[active]) choose(matches[active]);
      else if (e.key === 'Escape') { closeList(); box.value = data.stocks[symbol].name; }
    };
  }

  /* The answer */
  function amount() {
    const value = Number($('amount').value.replace(/[$,\s]/g, ''));
    return value > 0 && value <= LARGEST ? value : null;
  }

  function showWorth() {
    const stock = data.stocks[symbol], value = amount(), ok = value !== null;
    $('amount').setAttribute('aria-invalid', !ok);
    $('amount-problem').textContent = ok ? '' : 'Type an amount above zero, like 1,000.';
    const money = (v) => v.toLocaleString('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: value < 100 ? 2 : 0, minimumFractionDigits: value < 100 ? 2 : 0 });
    $('worth').textContent = ok ? `${data.sample ? 'In three trading days' : `By ${date(data.next.at(-1), { weekday: 'short', day: 'numeric', month: 'short' })}`}, ${money(value)} in ${stock.name} would probably be worth between ${money(value * (1 + stock.down / 100))} and ${money(value * (1 + stock.up / 100))}.` : '';
  }

  function showAnswer() {
    const stock = data.stocks[symbol], { up, down, typical, usual, inside, level, source, odds } = stock;
    $('stock-name').textContent = data.sample ? stock.name : `${stock.name} (${symbol})`;
    const short = { weekday: 'short', day: 'numeric', month: 'short' };
    $('by').textContent = data.sample ? 'Likely range over the next three trading days' : `Likely range by the close on ${date(data.next.at(-1), short)}, counted from ${date(data.checked.at(-1), short)}`;
    $('ends').replaceChildren(element('span', `▲ ${signed(up)}`, 'rise'), element('span', `▼ ${signed(down)}`, 'fall'));
    $('level').textContent = `Jumpier than usual for ${stock.name}`;
    $('level').hidden = level !== 'jumpy';
    const others = Object.values(data.stocks), calmer = others.filter((o) => o.up < up).length;
    $('reliable').textContent = `In past checks, ${stock.name} ended inside its range ${Math.round(inside * 100)} times out of 100. ${source === 'average' ? "The neural network couldn't beat a simple 60-day average here, so this range uses the average." : 'This range comes from the neural network.'}`;
    $('typical').textContent = `Right now a normal three-day move is about ${percent(typical)}, up or down. Over the long run it's ${percent(usual)}.`;
    $('compared').textContent = `Its range is wider than ${calmer} of the other ${others.length - 1} stocks here. Wider means riskier.`;
    NasdockOdds.way($('way-odds'), odds, data.results.outcomes.close);
    $('way-text').textContent = `${odds[0] > odds[2] ? "Don't read much into up beating down. Prices have just gone up more often over the years. " : ''}Nasdock can't tell which way this one will go.`;
    showWorth();
  }

  /* Track record */
  async function showRecord() {
    const wanted = symbol, { name } = data.stocks[symbol];
    $('record-title').textContent = `${name}: past checks`;
    let record;
    try { record = await NasdockRecord(symbol); } catch {
      if (wanted === symbol) { $('record-text').textContent = "Couldn't load the past checks. Check your connection, then pick the stock again."; $('chart').replaceChildren(); $('days').replaceChildren(); }
      return;
    }
    if (wanted !== symbol) return;
    const { horizon } = data.results, all = [...data.checked, ...data.next];
    const rows = data.checked.map((day, i) => {
      const up = record.up[i], down = record.down[i], moved = record.moved[i];
      return { day, end: all[i + horizon], label: date(day, { day: 'numeric', month: 'short', year: '2-digit' }), up, down, moved, missed: moved !== undefined && (moved > up || moved < down) };
    }).slice(-days);
    const known = rows.filter((r) => r.moved !== undefined), missed = known.filter((r) => r.missed).length;
    $('record-text').textContent = `Out of ${known.length} checks, the price ended inside the range ${known.length - missed} times. The other ${missed}, it didn't.`;
    $('chart').setAttribute('aria-label', `Three-day moves of ${name} against their likely ranges, ${date(rows[0].day)} to ${date(rows.at(-1).day)}`);
    const result = (r) => (r.moved === undefined ? 'Not known yet' : `${r.moved >= 0 ? '▲' : '▼'} ${signed(r.moved)}`);
    NasdockChart.draw($('chart'), {
      rows,
      describe: (r) => {
        const move = element('div'), range = element('div');
        move.append(element('b', result(r)), r.moved === undefined ? '' : ` by ${date(r.end)}`);
        range.append(element('b', `${signed(r.down)} to ${signed(r.up)}`), ' likely range');
        return [element('div', `Checked ${date(r.day)}`), move, range, ...(r.missed ? [element('div', 'Ended outside the range')] : [])];
      },
    });
    table($('days'), ['Checked on', 'Likely range', 'Moved in three days', 'Inside?'],
      rows.toReversed().map((r) => [date(r.day), `${signed(r.down)} to ${signed(r.up)}`, result(r), r.moved === undefined ? '' : r.missed ? 'No' : 'Yes']));
  }

  /* The price chart is only loaded when asked for, because it comes from another company. */
  function closeLive() {
    $('live-chart').hidden = true;
    $('live-chart').replaceChildren();
    $('live-open').textContent = 'Show the price chart';
  }

  function openLive() {
    const box = element('div', undefined, 'tradingview-widget-container'), inner = element('div', undefined, 'tradingview-widget-container__widget');
    const credit = element('div', undefined, 'tradingview-widget-copyright'), link = element('a', 'Chart by TradingView');
    link.href = 'https://www.tradingview.com/';
    link.rel = 'noopener nofollow';
    link.target = '_blank';
    credit.append(link);
    const script = element('script', JSON.stringify({
      symbol: `${data.stocks[symbol].exchange}:${symbol.replace('-', '.')}`, interval: 'D', range: '3M', style: '3', locale: 'en',
      theme: document.documentElement.dataset.theme, autosize: true, hide_side_toolbar: true, allow_symbol_change: false,
    }));
    script.async = true;
    script.src = 'https://s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js';
    script.onerror = () => { inner.textContent = "Couldn't load the price chart. Check your connection and try again."; };
    box.style.height = '390px';
    inner.style.height = '100%';
    box.append(inner, credit, script);
    $('live-chart').hidden = false;
    $('live-chart').replaceChildren(box);
    $('live-open').textContent = 'Hide the price chart';
  }

  function choose(next) {
    symbol = next;
    closeList();
    $('search').value = data.stocks[symbol].name;
    history.replaceState(null, '', `#${symbol}`);
    remember('stock', symbol);
    chips($('popular'), (data.sample ? Object.keys(data.stocks).filter((_, i) => i % 2 === 0) : POPULAR.filter((s) => data.stocks[s])).map((s) => [data.stocks[s].name.replace(/ fund.*/, ''), s]), (s) => s === symbol, choose);
    closeLive();
    showAnswer();
    showRecord();
  }

  function showRanges() {
    chips($('ranges'), RANGES, (n) => n === days, (n) => { days = n; showRanges(); showRecord(); });
  }

  function showResults() {
    const { page, new: fresh, outcomes, from, to } = data.results, count = (n) => n.toLocaleString('en-US');
    $('results-text').textContent = `${data.sample ? "These results come from 100 real US stocks, not the made-up ones on this page. " : ''}I tried it on ${count(page.checks)} past checks, from ${date(from)} to ${date(to)}. It never trained on those dates, and it had never seen most of these companies. I was hoping the price would end inside the range 8 times out of 10. It came close.`;
    $('facts').replaceChildren(...[
      ['Ended inside the range', `${Math.round(page.inside * 100)} in 100`],
      ['Most likely pick was right', `${Math.round(outcomes.test.right * 100)} in 100`],
      ['Ranges against a simple average, on new companies', `${Math.round((1 - fresh.network.score / fresh.average.score) * 100)}% better`],
    ].map(([name, value]) => { const box = element('div'); box.append(element('dt', name), element('dd', value)); return box; }));
  }

  function setTheme(theme) {
    document.documentElement.dataset.theme = theme;
    const label = `Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`;
    $('theme').setAttribute('aria-label', label);
    $('theme').title = label;
  }

  /* The game alone, for a small frame on another page. It follows the theme of the page around it. */
  function showCard() {
    $('message').hidden = true;
    $('main').hidden = false;
    if (data.sample) $('game-text').textContent = "Here's how a made-up stock has been moving, three days at a time. Up or down means by more than 2%.";
    try {
      const around = parent.document.documentElement, follow = () => setTheme(around.dataset.theme === 'dark' ? 'dark' : 'light');
      if (parent !== window) { follow(); new MutationObserver(follow).observe(around, { attributes: true, attributeFilter: ['data-theme'] }); }
    } catch { /* the page around it is on another site, so the visitor's own setting stays */ }
    NasdockGame.begin(data);
    new ResizeObserver(() => NasdockGame.redraw()).observe($('game-chart'));
  }

  /* The whole page with invented companies. See nasdock/sample.py. There is no real price chart to show for those. */
  function showSample() {
    $('message').textContent = `Sample data: these ${Object.keys(data.stocks).length} companies are made up and their prices are simulated. The ranges and chances come from the real model.`;
    $('message').className = 'sample';
    $('message').hidden = false;
    $('live').hidden = true;
    $('search').placeholder = 'Company name';
    $('popular').setAttribute('aria-label', 'Example companies');
    $('game-text').textContent = $('game-text').textContent.replace('mystery', 'made-up');
  }

  async function load() {
    setTheme(document.documentElement.dataset.theme);
    $('theme').onclick = () => {
      const theme = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
      setTheme(theme);
      if (!$('live-chart').hidden) openLive();
      try { localStorage.setItem('nasdock-theme', theme); } catch { /* the theme still applies to this visit */ }
    };
    try {
      const answer = await fetch('data.json');
      if (!answer.ok) throw new Error(answer.status);
      data = await answer.json();
    } catch {
      $('message').textContent = "Nasdock couldn't load its data. Check your connection, then reload the page.";
      return;
    }
    if (document.documentElement.classList.contains('in-card')) return showCard();
    // The three days may already have started or passed if the data has not been updated for a while.
    const old = !data.sample && new Date(`${data.next[1]}T12:00`) < new Date();
    $('message').textContent = old || !data.updated ? `Heads up: these ranges haven't been updated since the close on ${date(data.checked.at(-1))}.` : '';
    $('message').hidden = !$('message').textContent;
    $('main').hidden = false;
    if (data.sample) showSample();
    setUpSearch();
    $('amount').oninput = () => { showWorth(); if (amount() !== null) remember('amount', $('amount').value); };
    $('amount').onblur = () => { const value = amount(); if (value !== null) { $('amount').value = value.toLocaleString('en-US'); } };
    $('amount').onkeydown = (e) => { if (e.key === 'Enter') $('amount').blur(); };
    $('amount').value = remembered('amount') || $('amount').value;
    $('live-open').onclick = () => ($('live-chart').hidden ? openLive() : closeLive());
    showRanges();
    showResults();
    const asked = () => decodeURIComponent(location.hash.slice(1)).toUpperCase();
    choose([asked(), remembered('stock')].find((s) => data.stocks[s]) || Object.keys(data.stocks)[0]);
    addEventListener('hashchange', () => { if (data.stocks[asked()] && asked() !== symbol) choose(asked()); });
    NasdockGame.begin(data);
    let width = innerWidth;
    addEventListener('resize', () => { if (innerWidth !== width) { width = innerWidth; showRecord(); NasdockGame.redraw(); } });
  }

  load();
})();
