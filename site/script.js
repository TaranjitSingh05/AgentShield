(function () {
  var checkpoint = document.querySelector("[data-checkpoint]");
  var navToggle = document.querySelector("[data-nav-toggle]");
  var nav = document.querySelector("[data-nav]");
  var year = document.querySelector("[data-year]");

  if (year) year.textContent = String(new Date().getFullYear());

  if (navToggle && nav) {
    navToggle.addEventListener("click", function () {
      var open = nav.classList.toggle("is-open");
      navToggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
    nav.querySelectorAll("a").forEach(function (link) {
      link.addEventListener("click", function () {
        nav.classList.remove("is-open");
        navToggle.setAttribute("aria-expanded", "false");
      });
    });
  }

  if (!checkpoint) return;

  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)");
  var scan = checkpoint.querySelector("[data-scan]");
  var live = checkpoint.querySelector("[data-live]");
  var timer;
  var lastPhase = "";

  var copy = {
    approach: "Three files wait at the gate.",
    scan: "A scan line reads each document.",
    allow: "notes.txt — allow. No injection pattern matched. This is not a guarantee.",
    flag: "lecture.pdf — flag. Review it yourself before any assistant uses the file.",
    block: "payload.docx — block. Looks like an instruction override. Do not send it to a model.",
    hold: "One allowed through, one flagged, one blocked.",
    reset: "Three files wait at the gate.",
    static: "One allowed through, one flagged, one blocked."
  };

  var sequence = [
    { t: 0, phase: "approach" },
    { t: 1600, phase: "scan" },
    { t: 3000, phase: "allow" },
    { t: 5400, phase: "flag" },
    { t: 7800, phase: "block" },
    { t: 10400, phase: "hold" },
    { t: 12600, phase: "reset" }
  ];

  function applyPhase(phase) {
    if (checkpoint.classList.contains("is-static")) return;
    if (phase === lastPhase) return;
    lastPhase = phase;
    checkpoint.setAttribute("data-phase", phase);
    if (live) live.textContent = copy[phase] || copy.approach;
    if (scan) scan.classList.toggle("is-active", phase === "scan");
  }

  function setStatic(on) {
    checkpoint.classList.toggle("is-static", on);
    if (on) {
      lastPhase = "static";
      checkpoint.setAttribute("data-phase", "static");
      if (live) live.textContent = copy.static;
    }
  }

  function startLoop() {
    if (reduce.matches) return;
    if (timer) cancelAnimationFrame(timer);
    var start = performance.now();

    function tick(now) {
      if (reduce.matches) return;
      var elapsed = (now - start) % 14000;
      var phase = "approach";
      for (var i = 0; i < sequence.length; i++) {
        if (elapsed >= sequence[i].t) phase = sequence[i].phase;
      }
      applyPhase(phase);
      timer = requestAnimationFrame(tick);
    }
    timer = requestAnimationFrame(tick);
  }

  setStatic(reduce.matches);
  if (reduce.addEventListener) {
    reduce.addEventListener("change", function (e) {
      setStatic(e.matches);
      if (!e.matches) startLoop();
    });
  }
  if (!reduce.matches) startLoop();
})();
