// Each video is served as AV1 where the browser decodes it, else as H.264.
document.querySelectorAll("video[data-src]").forEach((video) => {
  const src = video.dataset.src;
  video.innerHTML =
    `<source src="${src}.av1.mp4" type='video/mp4; codecs="av01.0.08M.08"'>` +
    `<source src="${src}.mp4" type="video/mp4">`;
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

// A video plays only while it is on screen (the stepped ones are played by process.js).
const playback = new IntersectionObserver(
  (entries) =>
    entries.forEach((entry) =>
      entry.isIntersecting ? entry.target.play() : entry.target.pause(),
    ),
  { threshold: 0.4 },
);
document.querySelectorAll("video:not(.stepped)").forEach((video) => playback.observe(video));

const tabs = document.querySelectorAll(".tabs button");
tabs.forEach((tab) =>
  tab.addEventListener("click", () =>
    tabs.forEach((other) => {
      other.ariaPressed = other === tab;
      document.getElementById(other.dataset.panel).hidden = other !== tab;
    }),
  ),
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
const show = (k) =>
  stages.forEach((stage, i) => {
    stage.hidden = i !== k;
    stepper.children[i].ariaPressed = i === k;
  });
stages.forEach((stage, k) => {
  const button = document.createElement("button");
  button.type = "button";
  button.innerHTML = `<b>${k + 1}</b><span>${stage.querySelector("h3").textContent}</span>`;
  button.addEventListener("click", () => show(k));
  stepper.append(button);
  if (k === stages.length - 1) return;
  const next = document.createElement("button");
  next.type = "button";
  next.className = "next";
  next.textContent = "Next step";
  next.addEventListener("click", () => show(k + 1));
  stage.querySelector(".words").append(next);
});
show(0);
