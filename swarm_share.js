/**
 * Deep-link helpers for the 21-Agent Swarm Multiplexer deck.
 * Browser: <script src="swarm_share.js"></script> exposes window.SwarmShare.
 * Node: require('./swarm_share.js') returns the same API (tested directly).
 * Accepted hashes: `#cadre=Security`, `#agent=VIGIL`,
 * `#cadre=Code&agent=NEXUS`. Cadres validate against the provided allowlist
 * (exact match); agents validate as tight `[A-Za-z0-9_-]{1,32}` tokens and the
 * page confirms the card exists. Anything else resolves to nulls (page falls
 * back to the full All-Agents deck) — never throws, never touches secrets.
 */
(function (root, factory) {
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = factory();
  } else {
    root.SwarmShare = factory();
  }
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  var TOKEN_RE = /^[A-Za-z0-9_-]{1,32}$/;

  function cleanToken(value) {
    if (typeof value !== 'string') return null;
    var t = value.trim();
    if (!TOKEN_RE.test(t)) return null;
    return t;
  }

  function parseSwarmHash(hash, cadres) {
    var out = { cadre: null, agent: null };
    if (typeof hash !== 'string') return out;
    var h = hash.trim();
    if (h.charAt(0) === '#') h = h.slice(1);
    if (!h) return out;
    var parts = h.split('&');
    for (var i = 0; i < parts.length; i++) {
      var kv = parts[i].split('=');
      if (kv.length !== 2) continue;
      var k = kv[0].trim().toLowerCase();
      if (k === 'cadre') {
        var c = cleanToken(kv[1]);
        if (c && Array.isArray(cadres) && cadres.indexOf(c) !== -1) out.cadre = c;
      } else if (k === 'agent') {
        var a = cleanToken(kv[1]);
        if (a) out.agent = a.toUpperCase();
      }
    }
    return out;
  }

  function buildSwarmHash(sel) {
    sel = sel || {};
    var bits = [];
    var c = cleanToken(sel.cadre);
    if (c && c !== 'All') bits.push('cadre=' + c);
    var a = cleanToken(sel.agent);
    if (a) bits.push('agent=' + a.toUpperCase());
    if (!bits.length) return '';
    return '#' + bits.join('&');
  }

  function describeSwarmSelection(sel, cadres) {
    sel = sel || {};
    var c = cleanToken(sel.cadre);
    if (c && Array.isArray(cadres) && cadres.indexOf(c) === -1) c = null;
    var a = cleanToken(sel.agent);
    if (a) a = a.toUpperCase();
    if (c && c !== 'All' && a) return c + ' cadre · Agent ' + a;
    if (c && c !== 'All') return c + ' cadre · all agents';
    if (a) return 'All cadres · Agent ' + a;
    return 'All agents · full deck';
  }

  return {
    parseSwarmHash: parseSwarmHash,
    buildSwarmHash: buildSwarmHash,
    cleanToken: cleanToken,
    describeSwarmSelection: describeSwarmSelection
  };
});
