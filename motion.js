(function () {
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var html = document.documentElement;
  html.classList.add("js");

  function watchReveals() {
    var els = document.querySelectorAll(".watch");
    if (reduce || !("IntersectionObserver" in window)) {
      for (var i = 0; i < els.length; i++) els[i].classList.add("in-view", "ticking");
      return;
    }
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (!en.isIntersecting) return;
        en.target.classList.add("in-view", "ticking");
        io.unobserve(en.target);
      });
    }, { threshold: 0.28 });
    for (var j = 0; j < els.length; j++) io.observe(els[j]);
  }

  function tabBox(tabs, btn) {
    var tr = tabs.getBoundingClientRect();
    var br = btn.getBoundingClientRect();
    return {
      left: br.left - tr.left + tabs.scrollLeft,
      top: br.top - tr.top + tabs.scrollTop,
      width: br.width,
      height: br.height
    };
  }

  function placePill(pill, box) {
    pill.style.left = box.left + "px";
    pill.style.top = box.top + "px";
    pill.style.width = box.width + "px";
    pill.style.height = box.height + "px";
  }

  function glideTabs() {
    var tabs = document.querySelector(".tabs");
    if (!tabs) return;
    tabs.classList.add("has-pill");
    var pill = tabs.querySelector(".tab-pill");
    if (!pill) {
      pill = document.createElement("span");
      pill.className = "tab-pill";
      pill.setAttribute("aria-hidden", "true");
      tabs.insertBefore(pill, tabs.firstChild);
    }
    var current = tabs.querySelector("button[aria-current='step']") || tabs.querySelector("button");
    if (!current) return;
    var next = tabBox(tabs, current);
    var prev = {
      left: parseFloat(pill.style.left) || next.left,
      top: parseFloat(pill.style.top) || next.top,
      width: parseFloat(pill.style.width) || next.width,
      height: parseFloat(pill.style.height) || next.height
    };
    var same = Math.abs(prev.left - next.left) < 1 && Math.abs(prev.top - next.top) < 1 && Math.abs(prev.width - next.width) < 1;
    if (reduce || !pill.style.width || same) {
      pill.classList.remove("is-gliding", "lead-right", "lead-left");
      placePill(pill, next);
      return;
    }
    var goingRight = next.left + next.width / 2 >= prev.left + prev.width / 2;
    pill.classList.remove("lead-right", "lead-left");
    pill.classList.add("is-gliding", goingRight ? "lead-right" : "lead-left");
    if (goingRight) {
      pill.style.left = prev.left + "px";
      pill.style.top = next.top + "px";
      pill.style.height = next.height + "px";
      pill.style.width = (next.left + next.width - prev.left) + "px";
      window.setTimeout(function () {
        pill.style.left = next.left + "px";
        pill.style.width = next.width + "px";
      }, 90);
    } else {
      pill.style.left = next.left + "px";
      pill.style.top = next.top + "px";
      pill.style.height = next.height + "px";
      pill.style.width = (prev.left + prev.width - next.left) + "px";
      window.setTimeout(function () {
        pill.style.width = next.width + "px";
      }, 90);
    }
    window.setTimeout(function () {
      pill.classList.remove("is-gliding", "lead-right", "lead-left");
      placePill(pill, next);
    }, 280);
  }

  function markDisabledTabs() {
    document.querySelectorAll(".tabs button[data-go]").forEach(function (btn) {
      if (btn.disabled) {
        btn.setAttribute("aria-disabled", "true");
        btn.title = "Finish the earlier steps to open this one.";
      } else {
        btn.removeAttribute("aria-disabled");
        btn.removeAttribute("title");
      }
    });
  }

  function watchTabs() {
    var tabs = document.querySelector(".tabs");
    if (!tabs) return;
    glideTabs();
    markDisabledTabs();
    if ("MutationObserver" in window) {
      var mo = new MutationObserver(function () {
        glideTabs();
        markDisabledTabs();
      });
      mo.observe(tabs, { attributes: true, subtree: true, attributeFilter: ["aria-current", "disabled"] });
    }
    window.addEventListener("resize", function () {
      var pill = tabs.querySelector(".tab-pill");
      var current = tabs.querySelector("button[aria-current='step']");
      if (pill && current) placePill(pill, tabBox(tabs, current));
    });
    tabs.addEventListener("scroll", function () {
      var pill = tabs.querySelector(".tab-pill");
      var current = tabs.querySelector("button[aria-current='step']");
      if (pill && current) placePill(pill, tabBox(tabs, current));
    });
  }

  function buttonProgress(btn, work, done) {
    if (!btn || btn.getAttribute("data-busy") === "1") return;
    var label = btn.getAttribute("data-label") || btn.textContent;
    btn.setAttribute("data-label", label);
    var err = document.getElementById("draft-err");
    if (err) {
      err.textContent = "";
      err.classList.remove("on");
    }
    function restore() {
      btn.removeAttribute("data-busy");
      btn.classList.remove("is-progress", "is-done");
      btn.disabled = false;
      btn.textContent = label;
      btn.removeAttribute("aria-busy");
    }
    function fail(message) {
      restore();
      if (err) {
        err.textContent = message;
        err.classList.add("on");
      }
    }
    btn.setAttribute("data-busy", "1");
    btn.setAttribute("aria-busy", "true");
    try {
      work();
    } catch (e) {
      fail("The draft did not finish. Check the names and try Draft the packet again.");
      return;
    }
    if (reduce) {
      restore();
      done();
      return;
    }
    btn.classList.add("is-progress");
    btn.disabled = true;
    btn.innerHTML = "<span class=\"btn-progress\" aria-hidden=\"true\"><span class=\"btn-progress-fill\"></span></span><span class=\"sr-only\">Drafting the packet</span>";
    var fill = btn.querySelector(".btn-progress-fill");
    window.requestAnimationFrame(function () {
      if (fill) fill.style.width = "100%";
    });
    window.setTimeout(function () {
      btn.classList.add("is-done");
      restore();
      done();
    }, 240);
  }

  function glidePlans() {
    var cards = document.querySelectorAll(".plan-wrap");
    if (!cards.length) return;
    function show(card) {
      card.classList.add("is-in");
    }
    if (reduce || !("IntersectionObserver" in window)) {
      for (var i = 0; i < cards.length; i++) show(cards[i]);
      return;
    }
    html.classList.add("plan-glide");
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (!en.isIntersecting) return;
        show(en.target);
        io.unobserve(en.target);
      });
    }, { threshold: 0.18, rootMargin: "0px 0px -8% 0px" });
    for (var j = 0; j < cards.length; j++) {
      cards[j].style.setProperty("--glide-from", j % 2 === 0 ? "-28px" : "28px");
      var box = cards[j].getBoundingClientRect();
      if (box.top < window.innerHeight && box.bottom > 0) show(cards[j]);
      else io.observe(cards[j]);
      cards[j].addEventListener("focusin", function () { show(this); });
    }
  }

  watchReveals();
  watchTabs();
  glidePlans();

  window.TFTMotion = {
    reduce: reduce,
    glideTabs: glideTabs,
    buttonProgress: buttonProgress
  };
})();
