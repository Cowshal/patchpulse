/* PatchPulse analysis in the browser: the keyword path of pulse.build_report, ported line for line.
   test_pulse.py checks that both give the same report for the same reviews. */
(function (root) {
  var THEMES = ['crash', 'performance', 'controls', 'balance', 'anticheat'];
  var LABELS = {
    crash: ['Crash and launch', 'Crash'], performance: ['Performance', 'Performance'], controls: ['Controls', 'Controls'],
    balance: ['Balance', 'Balance'], anticheat: ['Anti-cheat and mods', 'Anti-cheat']
  };
  // Same patterns as common.KEYWORDS. JS's \b only knows ASCII letters ("opções" would match \bop\b),
  // so word edges are spelled out with Unicode classes, as Python's \b treats them.
  function kw(src) {
    return new RegExp(src.replace(/\\b(?=\w)/g, '(?<![\\p{L}\\p{N}_])').replace(/\\b/g, '(?![\\p{L}\\p{N}_])'), 'iu');
  }
  var KEYWORDS = {
    crash: kw("crash|ctd|freez|black screen|bsod|won'?t (launch|start|load)|can'?t (launch|start)|not launching"),
    performance: kw('fps|frame ?rate|stutter|\\blag(s|gy|ging)?\\b|optimi[sz]|performance|frame ?drop|low end|runs? (bad|poor|terrible)'),
    controls: kw('control|keybind|rebind|mouse|controller|aim assist|sensitivity|input|keyboard|gamepad'),
    balance: kw('nerf|buff|balanc|overpowered|underpowered|\\bop\\b|meta|too (easy|hard)|difficult'),
    anticheat: kw('anti-? ?cheat|\\beac\\b|kernel|\\bmods?\\b|modd(ing|ers?)\\b')
  };
  // PatchPraise: what positive reviews praise. Checked against Helldivers 2 reviews (README).
  var PRAISE = ['content', 'runs', 'devs', 'feel', 'together'];
  var PRAISE_LABELS = {
    content: ['New content', 'Content'], runs: ['Runs better', 'Runs better'], devs: ['Developers listening', 'Devs'],
    feel: ['Balance and feel', 'Feel'], together: ['Playing together', 'Together']
  };
  // Praise wording, not bare topics: positive reviews in a bad week often say "the devs ruined it, still fun".
  var PRAISE_KEYWORDS = {
    content: kw('(new|latest) (warbond|weapon|mission|enem(y|ie)|faction|content|map|mode|update|stratagem)s? (is |are |was |were )?(so |really |very )?(great|amazing|awesome|fun|good|cool|sick|fire|peak)|(great|amazing|awesome|best|cool|fun) (new )?(update|warbond|content|dlc|weapon|mission|enem(y|ie)|stratagem|addition)s?|(love|loving) (the |all the )?new|(so much|lots of|tons of) (new )?content'),
    runs: kw('runs? (so |really |very )?(great|smooth|well|fine|better)|performance (is |has )?(better|great|improved|good)|no more (crash|lag|stutter)|(crash(es)?|bugs?|lag|stutter(ing)?) (are |is |got |were |was |have been |has been )?(fixed|gone|patched)|fixed the (crash|bug|lag|stutter|performance)|smooth(er)? (now|since)|optimi[sz]ation (is )?(better|great|improved)'),
    devs: kw('(devs?|developers?|arrowhead|studio) (actually |finally |really )?(listen(s|ed|ing)?|care[sd]?|fixed|delivered|cook(ed|ing))|(?<!(will|and|to|should|please|must|gotta|could|would|not|never) )listen(s|ed|ing)? to (the )?(community|players|feedback|us)|(great|amazing|awesome|best|good|love the|love these) (devs|developers)|great communication'),
    feel: kw('feels? (so |really |very )?(great|good|amazing|awesome|satisfying|better)|(great|amazing|satisfying|fun|tight) (gameplay|combat|gunplay)|well balanced|(love|loving) the (buffs?|balance|changes)|buffs? (are|were) (great|good|amazing)'),
    together: kw('(fun|great|best|blast|better|awesome|amazing|enjoy(able|ing)?|love it|play(ing)?) (it |this |this game )?with (my |your |some |the )?(friends?|buddies|squad|mates|randoms|randos)|(great|best|fun|amazing|awesome) co-? ?op|co-? ?op (is |was )?(great|fun|amazing|awesome)')
  };
  var WINDOW = 6, K = 3.0, MIN_COUNT = 10, MIN_TOTAL = 50, FLOOR = 0.01, DAY = 86400000;
  var MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  var PATCH_TITLE = /patch|update|hotfix|\b\d+\.\d+/i;

  function praiseTags(text) { return PRAISE.map(function (t) { return PRAISE_KEYWORDS[t].test(text) ? 1 : 0; }); }
  function keywordTags(text) { return THEMES.map(function (t) { return KEYWORDS[t].test(text) ? 1 : 0; }); }

  function median(xs) {
    var s = xs.slice().sort(function (a, b) { return a - b; }), n = s.length, m = n >> 1;
    return n % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
  }

  // Python's round(x, 2): ties go to the even digit.
  function round2(x) {
    var y = x * 100, f = Math.floor(y);
    var r = y - f === 0.5 ? (f % 2 === 0 ? f : f + 1) : Math.round(y);
    return r / 100;
  }

  function detectSpikes(share, count, total) {
    return share.map(function (s, i) {
      var past = share.slice(Math.max(0, i - WINDOW), i);
      if (past.length < 3 || count[i] < MIN_COUNT || total[i] < MIN_TOTAL) return false;
      var med = median(past);
      var mad = 1.4826 * median(past.map(function (p) { return Math.abs(p - med); }));
      return s > med + K * Math.max(mad, FLOOR);
    });
  }

  // PatchPraise's Fixed rule: the first week a complaint falls to half or less of a spike flagged in
  // the 6 weeks before, and at least 3 points below it. Returns the peak week per week, or null.
  function detectDrops(share, count, total) {
    var spiked = detectSpikes(share, count, total), done = {};
    return share.map(function (s, i) {
      if (total[i] < MIN_TOTAL) return null;
      var peak = null;
      for (var j = Math.max(0, i - WINDOW); j < i; j++) if (spiked[j] && (peak === null || share[j] > share[peak])) peak = j;
      if (peak === null || done[peak] || s > share[peak] / 2 || share[peak] - s < K * FLOOR) return null;
      done[peak] = true;
      return peak;
    });
  }

  function day(ms) { var d = new Date(ms); return MONTHS[d.getUTCMonth()] + ' ' + d.getUTCDate(); }
  function weekStart(ts) {  // Monday 00:00 UTC, as pandas' W-SUN period start
    var d = new Date(ts * 1000), midnight = Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate());
    return midnight - ((d.getUTCDay() + 6) % 7) * DAY;
  }
  function andList(items) {
    if (!items.length) return '';
    return [items.slice(0, -1).join(', '), items[items.length - 1]].filter(Boolean).join(' and ');
  }
  function patchLabel(title, ms) {
    var m = /\bversion\s+([\w.]+)|\b(\d+\.\d+(?:\.\d+)?)\b/i.exec(title);
    return m ? (m[1] || m[2]) : day(ms);
  }
  // Same as pulse.shorten; counts characters by code point, as Python does.
  function shorten(text, width) {
    width = width || 220;
    var chars = Array.from(text.trim().split(/\s+/).join(' '));
    if (chars.length <= width) return chars.join('');
    var cut = chars.slice(0, width - 1).join(''), space = cut.lastIndexOf(' ');
    return (space > 0 ? cut.slice(0, space) : cut).replace(/\s+$/, '') + '…';
  }
  function parseDate(ymd) { var p = ymd.split('-'); return Date.UTC(+p[0], p[1] - 1, +p[2]); }
  function ymd(ms) { return new Date(ms).toISOString().slice(0, 10); }

  function buildReport(appid, name, reviews, patches, methodNote) {
    if (!reviews.length) throw new Error('no reviews');
    var rows = reviews.map(function (r) { return { r: r, week: weekStart(r.ts) }; });
    var neg = rows.filter(function (x) { return !x.r.voted_up; });
    neg.forEach(function (x) { x.tags = keywordTags(x.r.text); });

    var weeks = Array.from(new Set(rows.map(function (x) { return x.week; }))).sort(function (a, b) { return a - b; });
    var idx = {}; weeks.forEach(function (w, i) { idx[w] = i; });
    var totals = weeks.map(function () { return 0; });
    rows.forEach(function (x) { totals[idx[x.week]]++; });
    var weekly = THEMES.map(function () { return weeks.map(function () { return 0; }); });
    neg.forEach(function (x) { x.tags.forEach(function (v, t) { weekly[t][idx[x.week]] += v; }); });

    var pats = patches.map(function (p) { return { ms: parseDate(p[0]), title: p[1] }; });
    var series = {}, baselines = {}, spikes = [];
    THEMES.forEach(function (t, ti) {
      var share = weekly[ti].map(function (c, i) { return c / totals[i]; });
      series[t] = share.map(function (s) { return round2(s * 100); });
      baselines[t] = weeks.map(function (_, i) { return i ? round2(median(series[t].slice(Math.max(0, i - WINDOW), i))) : 0; });
      detectSpikes(share, weekly[ti], totals).forEach(function (flag, i) {
        if (!flag) return;
        var wk = weeks[i];
        var near = pats.filter(function (p) { return p.ms >= wk - 7 * DAY && p.ms < wk + 7 * DAY; });
        var hits = neg.filter(function (x) { return x.week === wk && x.tags[ti]; })
          .map(function (x, n) { return { x: x, n: n }; })
          .sort(function (a, b) { return (b.x.r.votes_up - a.x.r.votes_up) || (a.n - b.n); })
          .slice(0, 2);
        spikes.push({
          id: t + '-' + i, theme: t, w: i, share: series[t][i], base: baselines[t][i],
          mentions: weekly[ti][i], what: LABELS[t][0] + ', week of ' + day(wk),
          patches: andList(near.map(function (p) { return patchLabel(p.title, p.ms); })),
          quotes: hits.map(function (h) { return shorten(h.x.r.text); })
        });
      });
    });

    var times = rows.map(function (x) { return x.r.ts * 1000; });
    var lo = Math.min.apply(null, times), hi = Math.max.apply(null, times);
    var top = Math.max.apply(null, THEMES.map(function (t) { return Math.max.apply(null, series[t]); }));
    return {
      game: name, appid: appid, method: 'keyword rules (no trained model for this game)' + (methodNote || ''),
      range: [day(lo) + ', ' + new Date(lo).getUTCFullYear(), day(hi) + ', ' + new Date(hi).getUTCFullYear()],
      n_reviews: rows.length, n_negative: neg.length,
      week_labels: weeks.map(day), totals: totals,
      themes: THEMES.map(function (t) { return { id: t, label: LABELS[t][0], short: LABELS[t][1] }; }),
      series: series, baselines: baselines, spikes: spikes,
      y_max: Math.max(10, Math.ceil(top / 10) * 10),
      patches: pats.map(function (p) { return { pos: Math.round((p.ms - weeks[0]) / DAY) / 7, label: patchLabel(p.title, p.ms), title: p.title, date: ymd(p.ms) }; }),
      metrics: null,
      rule: { window: WINDOW, k: K, min_count: MIN_COUNT, min_total: MIN_TOTAL }
    };
  }

  // PatchPraise report: Loved flags (praise jumps as a share of positive reviews) and Fixed flags (a
  // complaint falls to half of a recent spike; base is that spike). Same shape as buildReport, plus kind, groups and n_positive.
  function buildPraise(appid, name, reviews, patches, methodNote) {
    if (!reviews.length) throw new Error('no reviews');
    var rows = reviews.map(function (r) { return { r: r, week: weekStart(r.ts) }; });
    rows.forEach(function (x) { x.praise = x.r.voted_up ? praiseTags(x.r.text) : null; x.gripe = keywordTags(x.r.text); });
    var weeks = Array.from(new Set(rows.map(function (x) { return x.week; }))).sort(function (a, b) { return a - b; });
    var idx = {}; weeks.forEach(function (w, i) { idx[w] = i; });
    var totals = weeks.map(function () { return 0; });
    rows.forEach(function (x) { totals[idx[x.week]]++; });
    var pats = patches.map(function (p) { return { ms: parseDate(p[0]), title: p[1] }; });
    var series = {}, baselines = {}, spikes = [], themes = [];

    // kind: 'loved' counts positive reviews tagged with a praise theme; 'fixed' counts negative
    // reviews tagged with a complaint theme. Quotes are always positive reviews naming the theme.
    function track(kind, ids, labels, tagOf, counts, detect) {
      ids.forEach(function (t, ti) {
        themes.push({ id: t, label: labels[t][0], short: labels[t][1], group: kind });
        var weekly = weeks.map(function () { return 0; }), base = weeks.map(function () { return 0; });
        rows.forEach(function (x) { if (counts(x)) { base[idx[x.week]]++; if (tagOf(x)[ti]) weekly[idx[x.week]]++; } });
        var denom = kind === 'loved' ? base : totals;  // praise: share of that week's positive reviews
        var share = weekly.map(function (c, i) { return denom[i] ? c / denom[i] : 0; });
        series[t] = share.map(function (s) { return round2(s * 100); });
        baselines[t] = weeks.map(function (_, i) { return i ? round2(median(series[t].slice(Math.max(0, i - WINDOW), i))) : 0; });
        detect(share, weekly, denom).forEach(function (flag, i) {
          if (flag === false || flag === null) return;
          var wk = weeks[i];
          var near = pats.filter(function (p) { return p.ms >= wk - 7 * DAY && p.ms < wk + 7 * DAY; });
          var hits = rows.filter(function (x) { return x.week === wk && x.r.voted_up && (kind === 'loved' ? x.praise : x.gripe)[ti]; })
            .map(function (x, n) { return { x: x, n: n }; })
            .sort(function (a, b) { return (b.x.r.votes_up - a.x.r.votes_up) || (a.n - b.n); })
            .slice(0, 2);
          spikes.push({
            id: kind + '-' + t + '-' + i, kind: kind, theme: t, w: i, share: series[t][i], base: kind === 'fixed' ? series[t][flag] : baselines[t][i],
            mentions: weekly[i], what: labels[t][0] + ', week of ' + day(wk),
            patches: andList(near.map(function (p) { return patchLabel(p.title, p.ms); })),
            quotes: hits.map(function (h) { return shorten(h.x.r.text); })
          });
        });
      });
    }
    track('loved', PRAISE, PRAISE_LABELS, function (x) { return x.praise; }, function (x) { return x.r.voted_up; }, detectSpikes);
    track('fixed', THEMES, LABELS, function (x) { return x.gripe; }, function (x) { return !x.r.voted_up; }, detectDrops);
    spikes.sort(function (a, b) { return Math.abs(b.share - b.base) - Math.abs(a.share - a.base); });

    var times = rows.map(function (x) { return x.r.ts * 1000; });
    var lo = Math.min.apply(null, times), hi = Math.max.apply(null, times);
    var top = Math.max.apply(null, themes.map(function (t) { return Math.max.apply(null, series[t.id]); }));
    var positive = rows.filter(function (x) { return x.r.voted_up; }).length;
    return {
      kind: 'praise', game: name, appid: appid,
      copy: {
        product: 'PatchPraise', accent: '#5FD38D', empty: 'Nothing jumped this window',
        emptyText: 'No praise rose far enough above its ' + WINDOW + '-week median, and no complaint fell to half of a recent spike, so nothing was flagged. The chart still shows each theme week by week.',
        fact: ['Positive reviews', positive], sibling: ['See what players complained about', '/patchpulse/check/?id=' + appid]
      }, method: 'keyword rules' + (methodNote || ''),
      range: [day(lo) + ', ' + new Date(lo).getUTCFullYear(), day(hi) + ', ' + new Date(hi).getUTCFullYear()],
      n_reviews: rows.length, n_negative: rows.length - positive, n_positive: positive,
      week_labels: weeks.map(day), totals: totals, themes: themes,
      // Each group gets its own chart scale: praise sits near 2%, complaints can reach 50%.
      groups: [['loved', 'What players loved', PRAISE], ['fixed', 'What got fixed', THEMES]].map(function (g) {
        var peak = Math.max.apply(null, g[2].map(function (t) { return Math.max.apply(null, series[t]); }));
        return { id: g[0], label: g[1], themes: g[2].slice(), y_max: Math.max(10, Math.ceil(peak / 10) * 10) };
      }),
      series: series, baselines: baselines, spikes: spikes,
      y_max: Math.max(10, Math.ceil(top / 10) * 10),
      patches: pats.map(function (p) { return { pos: Math.round((p.ms - weeks[0]) / DAY) / 7, label: patchLabel(p.title, p.ms), title: p.title, date: ymd(p.ms) }; }),
      metrics: null,
      rule: { window: WINDOW, k: K, min_count: MIN_COUNT, min_total: MIN_TOTAL }
    };
  }

  // Patch candidates from Steam announcements: [[YYYY-MM-DD, title]], sorted, as fetch.fetch_patches.
  function patchesFrom(news, days, nowMs) {
    var cutoff = nowMs / 1000 - days * 86400;
    return news.filter(function (n) { return n.date >= cutoff && PATCH_TITLE.test(n.title); })
      .map(function (n) { return [ymd(n.date * 1000), n.title]; })
      .sort(function (a, b) { return a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : a[1] < b[1] ? -1 : a[1] > b[1] ? 1 : 0; });
  }

  // Fill dashboard.html with a report, as pulse.render_page does. Review text only enters the page
  // escaped (noscript rows) or as JSON with "<" written as \u003c, so it can't close the script tag.
  function fillTemplate(page, data, homeHtml) {
    function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return '&#' + c.charCodeAt(0) + ';'; }); }
    var copy = data.copy || {}, product = copy.product || 'PatchPulse';
    var rows = data.spikes.map(function (s) { return '<li>' + esc(s.what) + ': ' + s.share.toFixed(1) + '%, was ' + s.base.toFixed(1) + '%</li>'; }).join('')
      || '<li>' + esc(copy.empty || 'No spikes flagged in this window.') + '</li>';
    return page.split('{{HOME}}').join(homeHtml)
      .split('{{TITLE}}').join(esc(product + ': ' + data.game))
      .split('{{NOSCRIPT_ROWS}}').join(rows)
      .split('{{DATA_JSON}}').join(JSON.stringify(data).replace(/</g, '\\u003c'));
  }

  var api = { fillTemplate: fillTemplate, buildReport: buildReport, buildPraise: buildPraise, praiseTags: praiseTags, detectDrops: detectDrops, patchesFrom: patchesFrom, shorten: shorten, keywordTags: keywordTags };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.PatchPulse = api;
})(this);
