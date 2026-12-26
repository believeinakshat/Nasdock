/* Ten rounds: did the price rise, fall or stay close over the next three days? Every round is real, from the track
   record. The rival, Nasdock, always picks the likeliest of the three for that stock on that day. */
(() => {
  const ROUNDS = 10, SHOWN = 40;
  const $ = (id) => document.getElementById(id);
  const percent = (v) => `${Math.abs(v).toFixed(1)}%`;
  const buttons = ['up', 'close', 'down'].map($);
  let data, round, you, them, today, answered, used, deals = 0;

  async function pick() {
    const names = Object.keys(data.stocks), { horizon } = data.results;
    for (;;) {
      const symbol = names[Math.floor(Math.random() * names.length)];
      if (used.has(symbol)) continue;
      const { moved, rise, fall } = await NasdockRecord(symbol);
      const first = SHOWN + horizon, i = first + Math.floor(Math.random() * (moved.length - first));
      used.add(symbol);
      return { name: data.stocks[symbol].name, i, moved, odds: [rise[i], 100 - rise[i] - fall[i], fall[i]], result: NasdockOdds.result(moved[i], data.results.outcomes.close) };
    }
  }

  function drawRound() {
    const { moved, i } = today, { horizon } = data.results;
    // The last bar is the latest move already known on the day you guess. The one you guess has its own place.
    const rows = moved.slice(i - horizon - SHOWN + 1, i - horizon + 1).map((m) => ({ moved: m }));
    NasdockChart.draw($('game-chart'), { rows, next: { moved: answered ? moved[i] : undefined } });
    $('game-chart').setAttribute('role', 'img');
    $('game-chart').setAttribute('aria-label', `Recent three-day moves. The last five were ${moved.slice(i - horizon - 4, i - horizon + 1).map((v) => `${v >= 0 ? 'up' : 'down'} ${percent(v)}`).join(', ')}.`);
  }

  function drawOdds() {
    NasdockOdds.way($('game-way'), today.odds, data.results.outcomes.close, answered ? today.moved[today.i] : undefined);
  }

  async function deal() {
    const mine = ++deals;
    buttons.forEach((b) => { b.disabled = true; });
    let next;
    try { next = await pick(); } catch {
      $('game-result').textContent = "Couldn't load the next round. Check your connection and try again.";
      buttons.forEach((b) => { b.hidden = true; });
      $('again').hidden = false;
      $('again').textContent = 'Try again';
      return;
    }
    if (mine !== deals) return;
    today = next;
    answered = false;
    buttons.forEach((b) => { b.disabled = false; });
    $('round').textContent = `${round} of ${ROUNDS}`;
    $('game-result').textContent = 'So, what did it do next?';
    buttons.forEach((b) => { b.hidden = false; });
    $('again').hidden = true;
    drawRound();
    drawOdds();
  }

  function answer(guess) {
    if (answered) return;
    answered = true;
    const { name, i, moved, odds, result } = today, theirs = NasdockOdds.top(odds);
    if (guess === result) you++;
    if (theirs === result) them++;
    $('you').textContent = you;
    $('them').textContent = them;
    const day = new Date(`${data.checked[i]}T12:00`).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' });
    const right = guess === result, rival = theirs === result;
    const both = right ? (rival ? 'Nasdock got it too.' : 'Nasdock missed it.') : rival ? 'Nasdock got that one.' : 'Nasdock missed it too.';
    let text = `${right ? 'Got it.' : 'Nope.'} ${name} ${percent(moved[i]) === '0.0%' ? 'hardly moved' : `went ${moved[i] >= 0 ? '▲ up' : '▼ down'} ${percent(moved[i])}`} ${data.sample ? 'over the next three trading days' : `in the three trading days after ${day}`}, so that counts as ${['up', 'staying close', 'down'][result]}. ${both}`;
    if (round === ROUNDS) text += you > them ? ` You win, ${you} to ${them}. Lucky, or good? Play again and find out.` : you < them ? ` Nasdock wins, ${them} to ${you}. Rematch?` : ` ${you} each. Call it a draw.`;
    $('game-result').textContent = text;
    buttons.forEach((b) => { b.hidden = true; });
    $('again').hidden = false;
    $('again').textContent = round === ROUNDS ? 'Play again' : 'Next round';
    $('again').focus({ preventScroll: true });
    drawRound();
    drawOdds();
  }

  function start() {
    round = 1; you = them = 0; used = new Set(); today = null;
    $('you').textContent = $('them').textContent = '0';
    return deal();
  }

  window.NasdockGame = {
    redraw: () => today && drawRound(),
    begin(loaded) {
      data = loaded;
      buttons.forEach((b, n) => { b.onclick = () => answer(n); });
      $('again').onclick = async () => {
        if (!today || !answered) await deal(); else if (round === ROUNDS) await start(); else { round++; await deal(); }
        $('up').focus({ preventScroll: true });
      };
      start();
    },
  };
})();
