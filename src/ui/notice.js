// The notice at the top of the map (owner, Dec 28): it shows only when a reading on screen is missing because a request
// failed, says which one, and can be closed. Closing it hides those readings' notice until they come back and fail again;
// their tiles keep the dash. No map or page code here, so tests/notice_test.mjs can read it.
const join = (a) => (a.length < 2 ? a.join('') : a.slice(0, -1).join(', ') + ' and ' + a[a.length - 1]);

/** What is missing, in words. tiles: names of the tiles; stations: names of the current stations on screen without their own arrow;
 *  noList: the list of stations itself is missing, so none of them is on the map; oldSince: the forecast shown is over an hour old,
 *  because a newer one could not be loaded, and this is when it came. warn: weather alerts and Coast Guard notices ('none' loaded, only 'part'
 *  of them, or alerts 'late': last checked at since), said first, because without them a warning could be in force that the app does not show. */
export function missingText(tiles, stations, noList = false, oldSince = null, { alerts = null, since = null, cg = null } = {}) {
  const out = (how, name) => (how === 'none' ? [name] : how === 'part' ? ['some ' + name] : []);
  const parts = [...out(alerts, 'weather alerts'), ...out(cg, 'Coast Guard notices'), ...tiles, ...(noList ? ['current stations'] : []), ...(stations.length === 1 ? ['current at ' + stations[0]] : stations.length ? [`${stations.length} current stations`] : [])];
  const s = join(parts), all = [alerts === 'late' && `Weather alerts last checked at ${since}.`, s && `${s[0].toUpperCase()}${s.slice(1)} didn’t load.`, oldSince && `Wind and Weather last loaded at ${oldSince}.`].filter(Boolean);
  return all.length ? all.join(' ') + ' Trying again.' : '';
}

/** Remembers what was closed. show(failing, onScreen) gives the notices still to show: failing = every key that is failing now,
 *  on screen or not; onScreen = those on screen. A key that no longer fails is forgotten, so a new failure shows again. */
export function closer() {
  const closed = new Set(); let shown = [];
  return {
    show(failing, onScreen) { for (const k of closed) if (!failing.includes(k)) closed.delete(k); shown = onScreen; return onScreen.some((k) => !closed.has(k)); },
    close() { for (const k of shown) closed.add(k); },
  };
}
