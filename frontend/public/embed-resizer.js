// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)
// Parent-page helper for the ticketBAR embed (/embed): resizes the iframe to
// its content and scrolls to the result after a registration. Messages are
// only accepted from the origin this script was loaded from and only from
// an iframe of this page. ES5 on purpose, no dependencies.
(function () {
  var script = document.currentScript;
  if (!script || !script.src) return;
  var match = /^(https?:\/\/[^\/?#]+)/i.exec(script.src);
  if (!match) return;
  var origin = match[1].toLowerCase();
  var MAX_HEIGHT = 50000;

  function isOurs(frame) {
    return !!frame.src && frame.src.toLowerCase().indexOf(origin + "/") === 0;
  }

  function frameFor(source) {
    if (!source) return null;
    var frames = document.getElementsByTagName("iframe");
    for (var i = 0; i < frames.length; i++) {
      if (frames[i].contentWindow === source && isOurs(frames[i])) return frames[i];
    }
    return null;
  }

  function valid(n) {
    return typeof n === "number" && isFinite(n) && n >= 0;
  }

  // Handshake: ask every iframe of ours to (re)send its height, now and
  // whenever one finishes loading, so a lost first message cannot happen.
  function hello(frame) {
    try {
      if (frame.contentWindow) frame.contentWindow.postMessage({ type: "ticketbar:hello" }, origin);
    } catch (e) {}
  }
  function greet() {
    var frames = document.getElementsByTagName("iframe");
    for (var i = 0; i < frames.length; i++) {
      var f = frames[i];
      if (!isOurs(f)) continue;
      if (!f.getAttribute("data-ticketbar")) {
        f.setAttribute("data-ticketbar", "1");
        f.addEventListener("load", function (e) { hello(e.currentTarget || e.target); });
      }
      hello(f);
    }
  }

  greet();
  document.addEventListener("DOMContentLoaded", greet);

  window.addEventListener("message", function (event) {
    if (event.origin !== origin) return;
    var data = event.data;
    if (!data || typeof data.type !== "string") return;
    var frame = frameFor(event.source);
    if (!frame) return;
    if (data.type === "ticketbar:height") {
      if (valid(data.height)) frame.style.height = Math.ceil(Math.min(data.height, MAX_HEIGHT)) + "px";
    } else if (data.type === "ticketbar:scroll") {
      if (!valid(data.top)) return;
      var y = frame.getBoundingClientRect().top + window.pageYOffset + Math.min(data.top, MAX_HEIGHT) - 16;
      var inView = y >= window.pageYOffset && y <= window.pageYOffset + window.innerHeight;
      if (!inView) window.scrollTo(0, Math.max(0, y));
    }
  });
})();
