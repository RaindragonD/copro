// Each video is served as AV1 where the browser decodes it, else as H.264.
document.querySelectorAll("video[data-src]").forEach((video) => {
  const src = video.dataset.src;
  video.innerHTML =
    `<source src="${src}.av1.mp4" type='video/mp4; codecs="av01.0.08M.08"'>` +
    `<source src="${src}.mp4" type="video/mp4">`;
});

// A video that has ended shows a button over its last frame to play it again.
document.querySelectorAll("video").forEach((video) => {
  const replay = document.createElement("button");
  replay.type = "button";
  replay.className = "replay";
  replay.ariaLabel = "Replay";
  replay.hidden = true;
  replay.innerHTML = '<svg aria-hidden="true"><use href="icons.svg#replay"/></svg>';
  replay.addEventListener("click", () => video.play());
  video.addEventListener("ended", () => (replay.hidden = false));
  for (const event of ["play", "seeking"]) video.addEventListener(event, () => (replay.hidden = true));
  video.after(replay);
});

// Stagger the entrance of siblings that reveal together.
document.querySelectorAll(".grid").forEach((grid) =>
  [...grid.children].forEach((child, i) => child.style.setProperty("--i", i % 3)),
);
document.querySelectorAll(".hero .reveal").forEach((el, i) => el.style.setProperty("--i", i));

const reveal = new IntersectionObserver(
  (entries) =>
    entries.forEach((entry) => {
      if (!entry.isIntersecting) return;
      entry.target.classList.add("shown");
      reveal.unobserve(entry.target);
    }),
  { threshold: 0.15 },
);
document.querySelectorAll(".reveal").forEach((el) => reveal.observe(el));

// A video plays only while it is on screen, and once: it stops at its end (process.js
// plays the stepped ones, and tasks.js hands over its player once it has a task).
const playback = new IntersectionObserver(
  (entries) =>
    entries.forEach(({ target, isIntersecting }) => {
      if (!isIntersecting) target.pause();
      else if (!target.ended) target.play();
    }),
  { threshold: 0.4 },
);
document.querySelectorAll("video:not(.stepped, #player)").forEach((video) => playback.observe(video));

const tabs = document.querySelectorAll(".tabs button");
tabs.forEach((tab) =>
  tab.addEventListener("click", () =>
    tabs.forEach((other) => {
      other.ariaPressed = other === tab;
      document.getElementById(other.dataset.panel).hidden = other !== tab;
    }),
  ),
);

// Any scroll down on the landing, however small, takes the page to the first section. Where the
// landing is taller than the window, its end is reached first.
const landing = document.querySelector(".hero");
const GLIDE = 420; // ms
const MARGIN = parseFloat(getComputedStyle(landing).paddingBottom); // nothing is written there
const end = () => landing.offsetHeight - parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop);
const leaving = () => scrollY + innerHeight >= landing.offsetHeight - MARGIN && scrollY < end() - 1;
let gliding = false;
const glide = () => {
  const from = scrollY;
  const start = performance.now();
  gliding = true;
  const step = (now) => {
    const t = Math.min(Math.max(now - start, 0) / GLIDE, 1);
    scrollTo({ top: from + (end() - from) * (1 - (1 - t) ** 3), behavior: "instant" });
    if (t < 1) requestAnimationFrame(step);
    else gliding = false;
  };
  requestAnimationFrame(step);
};

// The scroll that left the landing ends in the section, with all that a trackpad adds after the
// fingers are off. A new one starts after a pause, turns back, or is clearly faster.
let push = null; // that scroll: its last event's time, and its slowest speed so far
addEventListener(
  "wheel",
  (event) => {
    if (event.ctrlKey || event.target.closest("dialog")) return;
    if (push) {
      const speed = Math.abs(event.deltaY);
      const over = event.timeStamp - push.time > 120 || event.deltaY < 0 || speed > 2 * push.slowest + 10;
      push = { time: event.timeStamp, slowest: gliding ? speed : Math.min(speed, push.slowest) };
      if (gliding || !over) return event.preventDefault();
      push = null;
    }
    if (event.deltaY <= 0 || !leaving()) return;
    event.preventDefault();
    push = { time: event.timeStamp, slowest: event.deltaY };
    glide();
  },
  { passive: false },
);
let touch = null; // the finger's: where it came down, and whether it left the landing
addEventListener("touchstart", (event) => (touch = { y: event.touches[0].clientY, left: false }), { passive: true });
addEventListener(
  "touchmove",
  (event) => {
    if (touch.left) return event.preventDefault();
    if (event.touches.length > 1 || event.target.closest("dialog") || !event.cancelable) return;
    if (event.touches[0].clientY >= touch.y || !leaving()) return;
    event.preventDefault();
    touch.left = true;
    glide();
  },
  { passive: false },
);

// The menu marks the section near the top of the screen, a fifth down.
const place = new IntersectionObserver(
  (entries) =>
    entries.forEach(({ target, isIntersecting }) => {
      document.querySelector(`.menu [href="#${target.id}"]`).ariaCurrent = isIntersecting;
    }),
  { rootMargin: "-20% 0px -80% 0px" },
);
document.querySelectorAll("main section").forEach((section) => place.observe(section));

// The method one step at a time, under all of its headlines.
const stages = [...document.querySelectorAll("#walkthrough > li")];
const stepper = document.getElementById("stepper");
const next = document.getElementById("next");
let shown = 0;
const show = (k) => {
  shown = k;
  stages.forEach((stage, i) => {
    stage.hidden = i !== k;
    stepper.children[i].ariaPressed = i === k;
  });
  next.classList.toggle("done", k === stages.length - 1);
};
stages.forEach((stage, k) => {
  const button = document.createElement("button");
  button.type = "button";
  button.innerHTML = `<b>${k + 1}</b><span>${stage.querySelector("h3").textContent}</span>`;
  button.addEventListener("click", () => show(k));
  stepper.append(button);
});
next.addEventListener("click", () => show(shown + 1));
show(0);
