/* Score808 Livescore board
   Data: https://api.colatv88xd.cc/api/matches?date=YYYY-MM-DD
   - Football only (sportId 1), English names from node_api_data when present
   - Team & competition logos from the API
   - Live tracker iframe: widgets-livetracker.nami.com, id taken from the
     match animationUrl (same id the main site uses)
   - Full match info: https://tigoals.candil.eu.org/p/matchday.html?match={matchId}
   Auto-refreshes every 30 seconds. */
(function () {
  "use strict";

  var API = "https://api.colatv88xd.cc/api/matches?date=";
  var MATCH_CENTRE = "https://tigoals.candil.eu.org/p/matchday.html?match=";
  var TRACKER = "https://widgets-livetracker.nami.com/id/football" +
    "?profile=g9rzlugz3uxie81&trend=0&id={id}&timezone=%207%3A00";
  var REFRESH_MS = 30000;

  var PRIORITY = ["indonesia", "liga 1", "premier league", "champions league",
    "la liga", "serie a", "bundesliga", "ligue 1", "europa league",
    "fa cup", "copa del rey", "eredivisie", "saudi", "world cup"];

  var els = {
    matches: document.getElementById("matches"),
    title: document.getElementById("board-title"),
    updated: document.getElementById("updated-at"),
    search: document.getElementById("search"),
    picker: document.getElementById("date-picker"),
    trackerFrame: document.getElementById("tracker-iframe"),
    trackerTitle: document.getElementById("tracker-title"),
    trackerCentre: document.getElementById("tracker-centre")
  };

  var state = {
    date: todayStr(),
    filter: "all",
    query: "",
    matches: [],
    prevScores: {},
    trackerId: null,
    timer: null
  };

  function pad(n) { return (n < 10 ? "0" : "") + n; }
  function dateStr(d) { return d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate()); }
  function todayStr() { return dateStr(new Date()); }
  function shiftDate(str, days) {
    var p = str.split("-"), d = new Date(+p[0], +p[1] - 1, +p[2] + days);
    return dateStr(d);
  }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function priority(league) {
    var name = String(league || "").toLowerCase();
    for (var i = 0; i < PRIORITY.length; i++) {
      if (name.indexOf(PRIORITY[i]) !== -1) return i;
    }
    return PRIORITY.length;
  }

  function statusOf(m) {
    var text = String(m.match_status || "").toLowerCase();
    var code = parseInt(m.matchStatus, 10);
    if (code === 4 || text === "ht" || text.indexOf("half") !== -1) return "ht";
    if (code === 2 || text.indexOf("live") !== -1 || m.liveStatus === 2) return "live";
    if (code === 3 || code === 8 || code === 9 ||
        /finished|complete|ended|full.?time|^ft$/.test(text)) return "finished";
    return "upcoming";
  }

  function scoreOf(v) {
    if (Array.isArray(v)) return v.length ? v[0] : "";
    return v == null ? "" : v;
  }

  function trackerIdOf(m) {
    var url = m.animationUrl || m.animation_url || "";
    var match = /[?&]id=(\d+)/.exec(url);
    return match ? match[1] : null;
  }

  function normalize(raw) {
    var items = [];
    if (raw && raw.data && typeof raw.data === "object") {
      items = Array.isArray(raw.data) ? raw.data : Object.keys(raw.data).map(function (k) { return raw.data[k]; });
    } else if (Array.isArray(raw)) {
      items = raw;
    }
    var out = [];
    items.forEach(function (m) {
      if (!m || typeof m !== "object") return;
      var sport = m.sportId != null ? m.sportId : m.sport_id;
      if (sport != null && String(sport) !== "1") return; // football only
      var node = m.node_api_data || {};
      var home = (node.home_team && node.home_team.name) || m.homeTeamName || "";
      var away = (node.away_team && node.away_team.name) || m.awayTeamName || "";
      if (!home || !away) return;
      var ts = Number(m.matchTime || m.match_time || 0);
      if (ts && ts < 100000000000) ts *= 1000;
      out.push({
        id: m.matchId || m.match_id || "",
        league: (node.competition && node.competition.name) || m.competitionName || "Football",
        leagueLogo: (node.competition && node.competition.logo) || m.competitionLogo || "",
        home: home,
        away: away,
        homeLogo: (node.home_team && node.home_team.logo) || m.homeTeamLogo || "",
        awayLogo: (node.away_team && node.away_team.logo) || m.awayTeamLogo || "",
        kickoff: ts ? new Date(ts) : null,
        status: statusOf(m),
        homeScore: scoreOf(m.homeScore),
        awayScore: scoreOf(m.awayScore),
        trackerId: trackerIdOf(m)
      });
    });
    // Sorted by day and kick-off time (chronological). Competition
    // priority only breaks ties between matches at the same time.
    out.sort(function (a, b) {
      var ta = a.kickoff ? a.kickoff.getTime() : Infinity;
      var tb = b.kickoff ? b.kickoff.getTime() : Infinity;
      return (ta - tb) ||
        (priority(a.league) - priority(b.league)) ||
        a.league.localeCompare(b.league);
    });
    return out;
  }

  function minuteLabel(m) {
    if (!m.kickoff) return "LIVE";
    var mins = Math.floor((Date.now() - m.kickoff.getTime()) / 60000);
    if (mins < 0) return "LIVE";
    if (mins > 62) mins -= 15; // half-time break estimate
    if (mins > 90) return "90+'";
    return Math.max(1, mins) + "'";
  }

  function statusHtml(m) {
    var time = m.kickoff
      ? m.kickoff.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
      : "--:--";
    if (m.status === "live") {
      return '<div class="match-status is-live"><span class="time">' + minuteLabel(m) + '</span>LIVE</div>';
    }
    if (m.status === "ht") return '<div class="match-status is-ht"><span class="time">HT</span>Half-time</div>';
    if (m.status === "finished") return '<div class="match-status is-ft"><span class="time">FT</span>' + esc(time) + "</div>";
    return '<div class="match-status"><span class="time">' + esc(time) + "</span>Kick-off</div>";
  }

  function crestHtml(logo, name) {
    if (logo) {
      return '<img src="' + esc(logo) + '" alt="' + esc(name) + ' logo" loading="lazy" ' +
        'onerror="this.outerHTML=\'<span class=&quot;crest-fallback&quot; aria-hidden=&quot;true&quot;>' +
        esc(name.slice(0, 1).toUpperCase()) + '</span>\'">';
    }
    return '<span class="crest-fallback" aria-hidden="true">' + esc(name.slice(0, 1).toUpperCase()) + "</span>";
  }

  function teamHtml(name, logo, score, showScore, cls, changed) {
    return '<div class="team ' + cls + '">' + crestHtml(logo, name) +
      '<span class="name">' + esc(name) + "</span>" +
      (showScore
        ? '<span class="score' + (changed ? " score-changed" : "") + '">' + esc(score) + "</span>"
        : "") +
      "</div>";
  }

  function matchHtml(m) {
    var started = m.status !== "upcoming";
    var key = m.id || (m.home + "|" + m.away);
    var scoreKey = m.homeScore + "-" + m.awayScore;
    var changed = started && state.prevScores[key] && state.prevScores[key] !== scoreKey;
    var homeCls = "", awayCls = "";
    if (m.status === "finished" && m.homeScore !== "" && m.awayScore !== "") {
      if (+m.homeScore > +m.awayScore) { homeCls = "winner"; awayCls = "loser"; }
      if (+m.awayScore > +m.homeScore) { awayCls = "winner"; homeCls = "loser"; }
    }
    var selected = state.trackerId && m.trackerId === state.trackerId;
    return '<div class="match' + (selected ? " is-selected" : "") + '" role="button" tabindex="0" ' +
      'title="Tap to load the live tracker" ' +
      'data-tracker="' + esc(m.trackerId || "") + '" data-home="' + esc(m.home) +
      '" data-away="' + esc(m.away) + '" data-match="' + esc(m.id) + '">' +
      statusHtml(m) +
      '<div class="teams"><div class="match-league">' +
        (m.leagueLogo ? '<img src="' + esc(m.leagueLogo) + '" alt="' + esc(m.league) + ' logo" loading="lazy" onerror="this.remove()">' : "") +
        "<span>" + esc(m.league) + "</span></div>" +
        teamHtml(m.home, m.homeLogo, m.homeScore, started, homeCls, changed) +
        teamHtml(m.away, m.awayLogo, m.awayScore, started, awayCls, changed) +
      "</div>" +
      '<span class="match-chevron" aria-hidden="true">›</span></div>';
  }

  function visibleMatches() {
    var q = state.query.trim().toLowerCase();
    return state.matches.filter(function (m) {
      if (state.filter === "live" && m.status !== "live" && m.status !== "ht") return false;
      if (state.filter === "upcoming" && m.status !== "upcoming") return false;
      if (state.filter === "finished" && m.status !== "finished") return false;
      if (q && (m.home + " " + m.away + " " + m.league).toLowerCase().indexOf(q) === -1) return false;
      return true;
    });
  }

  function render() {
    var counts = { all: state.matches.length, live: 0, upcoming: 0, finished: 0 };
    var leagues = {};
    state.matches.forEach(function (m) {
      leagues[m.league] = true;
      if (m.status === "live" || m.status === "ht") counts.live++;
      else counts[m.status]++;
    });
    ["all", "live", "upcoming", "finished"].forEach(function (k) {
      var el = document.getElementById("count-" + k);
      if (el) el.textContent = "(" + counts[k] + ")";
    });
    document.getElementById("stat-live").textContent = counts.live;
    document.getElementById("stat-today").textContent = counts.all;
    document.getElementById("stat-leagues").textContent = Object.keys(leagues).length;

    var list = visibleMatches();
    if (!list.length) {
      els.matches.innerHTML = '<div class="empty"><p>No matches found' +
        (state.query ? ' for "' + esc(state.query) + '"' : " for this selection") +
        ".</p></div>";
      return;
    }
    // Group by day (kick-off date in the visitor's timezone); matches
    // inside each day are already sorted by kick-off time.
    var groups = [], byDay = {};
    list.forEach(function (m) {
      var key = m.kickoff ? dateStr(m.kickoff) : "tbc";
      if (!byDay[key]) {
        var label = "Kick-off to be confirmed";
        if (m.kickoff) {
          label = m.kickoff.toLocaleDateString("en-GB", {
            weekday: "long", day: "numeric", month: "long", year: "numeric"
          });
          if (key === todayStr()) label = "Today · " + label;
          else if (key === shiftDate(todayStr(), 1)) label = "Tomorrow · " + label;
          else if (key === shiftDate(todayStr(), -1)) label = "Yesterday · " + label;
        }
        byDay[key] = { name: label, items: [] };
        groups.push(byDay[key]);
      }
      byDay[key].items.push(m);
    });
    els.matches.innerHTML = groups.map(function (g) {
      return '<section class="league"><div class="league-head day-head">' +
        "<h3>" + esc(g.name) + '</h3><span class="league-count">' + g.items.length +
        (g.items.length === 1 ? " match" : " matches") + "</span></div>" +
        g.items.map(matchHtml).join("") + "</section>";
    }).join("");

    state.matches.forEach(function (m) {
      state.prevScores[m.id || (m.home + "|" + m.away)] = m.homeScore + "-" + m.awayScore;
    });
  }

  function setTracker(id, home, away, matchId) {
    if (id) {
      state.trackerId = id;
      els.trackerFrame.src = TRACKER.replace("{id}", encodeURIComponent(id));
    }
    els.trackerTitle.textContent = home + " vs " + away;
    if (matchId) {
      els.trackerCentre.href = MATCH_CENTRE + encodeURIComponent(matchId);
      els.trackerCentre.textContent = "Open Full Match Centre ↗";
      els.trackerCentre.setAttribute("aria-label", "Open full match centre for " + home + " vs " + away);
    }
    document.querySelectorAll(".match.is-selected").forEach(function (el) {
      el.classList.remove("is-selected");
    });
    if (id) {
      var row = document.querySelector('.match[data-tracker="' + id + '"]');
      if (row) row.classList.add("is-selected");
    }
  }

  function featuredTracker() {
    if (state.trackerId) return; // user already picked one
    var pick = null;
    for (var i = 0; i < state.matches.length; i++) {
      var m = state.matches[i];
      if (m.trackerId && (m.status === "live" || m.status === "ht")) { pick = m; break; }
      if (m.trackerId && !pick) pick = m;
    }
    if (pick) setTracker(pick.trackerId, pick.home, pick.away, pick.id);
  }

  function boardTitle() {
    var p = state.date.split("-");
    var d = new Date(+p[0], +p[1] - 1, +p[2]);
    var label = d.toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
    els.title.textContent = (state.date === todayStr() ? "Today · " : "") + label;
    els.picker.value = state.date;
  }

  function load() {
    boardTitle();
    fetch(API + state.date, { cache: "no-store" })
      .then(function (r) {
        if (!r.ok) throw new Error("HTTP " + r.status);
        return r.json();
      })
      .then(function (data) {
        state.matches = normalize(data);
        render();
        featuredTracker();
        els.updated.textContent = "Updated " +
          new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" }) +
          " · auto-refresh 30s";
      })
      .catch(function () {
        els.updated.textContent = "Connection problem — retrying…";
        if (!state.matches.length) {
          els.matches.innerHTML = '<div class="error-box"><p>Could not load matches right now.</p>' +
            '<button type="button" class="btn btn-primary" id="retry-btn">Try again</button></div>';
          var btn = document.getElementById("retry-btn");
          if (btn) btn.addEventListener("click", load);
        }
      });
  }

  function schedule() {
    clearInterval(state.timer);
    state.timer = setInterval(function () {
      if (!document.hidden) load();
    }, REFRESH_MS);
  }

  function changeDate(str) {
    state.date = str;
    state.matches = [];
    state.prevScores = {};
    els.matches.innerHTML = '<div class="skeleton" aria-hidden="true"></div>' +
      '<div class="skeleton" aria-hidden="true"></div><p class="loading-text">Loading matches…</p>';
    load();
  }

  document.getElementById("date-prev").addEventListener("click", function () {
    changeDate(shiftDate(state.date, -1));
  });
  document.getElementById("date-next").addEventListener("click", function () {
    changeDate(shiftDate(state.date, 1));
  });
  document.getElementById("date-today").addEventListener("click", function () {
    changeDate(todayStr());
  });
  els.picker.addEventListener("change", function () {
    if (els.picker.value) changeDate(els.picker.value);
  });
  els.search.addEventListener("input", function () {
    state.query = els.search.value;
    render();
  });
  document.querySelectorAll(".chip").forEach(function (chip) {
    chip.addEventListener("click", function () {
      document.querySelectorAll(".chip").forEach(function (c) { c.classList.remove("is-active"); });
      chip.classList.add("is-active");
      state.filter = chip.getAttribute("data-filter");
      render();
    });
  });
  function pickMatch(row) {
    if (!row) return;
    setTracker(row.getAttribute("data-tracker"), row.getAttribute("data-home"),
      row.getAttribute("data-away"), row.getAttribute("data-match"));
    document.querySelector(".tracker-card").scrollIntoView({ behavior: "smooth", block: "start" });
  }
  els.matches.addEventListener("click", function (e) {
    pickMatch(e.target.closest(".match"));
  });
  els.matches.addEventListener("keydown", function (e) {
    if (e.key !== "Enter" && e.key !== " ") return;
    var row = e.target.closest(".match");
    if (row) { e.preventDefault(); pickMatch(row); }
  });

  // Share buttons: native share sheet, fallback to copying the link
  function shareTigoals(btn) {
    var data = {
      title: "Tigoals Livescore",
      text: "Live football scores, fixtures and match tracker on Tigoals Livescore:",
      url: window.location.href.split("#")[0]
    };
    if (navigator.share) {
      navigator.share(data).catch(function () {});
    } else if (navigator.clipboard) {
      navigator.clipboard.writeText(data.url).then(function () {
        var old = btn.textContent;
        btn.textContent = "Link copied!";
        setTimeout(function () { btn.textContent = old; }, 2000);
      });
    }
  }
  ["share-btn", "share-btn-2"].forEach(function (id) {
    var btn = document.getElementById(id);
    if (btn) btn.addEventListener("click", function () { shareTigoals(btn); });
  });

  load();
  schedule();
})();
