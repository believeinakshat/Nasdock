/* Loads one stock's past checks, once. */
(() => {
  const loaded = new Map();
  window.NasdockRecord = (symbol) => {
    if (!loaded.has(symbol)) {
      const answer = fetch(`record/${encodeURIComponent(symbol)}.json`).then((r) => {
        if (!r.ok) throw new Error(r.status);
        return r.json();
      });
      answer.catch(() => loaded.delete(symbol));
      loaded.set(symbol, answer);
    }
    return loaded.get(symbol);
  };
})();
