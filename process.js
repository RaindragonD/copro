// The stages behind a task's policy, each opened by its link, `#<task>-<stage>`: the contact
// process and the plan share one clock, and have the step bar and the contact labels, drawn
// from videos/process/<task>.json: `steps` (each with the `time` it is reached, s) and
// `contacts` (each finger's state by frame, 0 none, 1 kept, 2 made, and its place in both
// videos, in thousandths). The simulated policy is a plain video.

const ICONS = {
  play: '<svg width="14" height="16"><path d="M1 0l13 8-13 8z"/></svg>',
  pause: '<svg width="14" height="16"><path d="M0 0h5v16H0zM9 0h5v16H9z"/></svg>',
};

const make = (tag, className, parent, html = "") => {
  const element = document.createElement(tag);
  element.className = className;
  element.innerHTML = html;
  if (tag === "button") element.type = "button";
  return parent.appendChild(element);
};

class Walk {
  constructor(dialog, data) {
    Object.assign(this, data);
    this.dialog = dialog;
    this.held = false; // paused by the reader, or at the end
    this.followed = this.pinned = null; // the finger pointed at, and the one clicked
    this.build(dialog.querySelector(".steps"));
    this.stages = {};
    for (const name of ["process", "plan"]) {
      const video = dialog.querySelector(`.${name} video`);
      const labels = this.contacts.map(() => make("span", "contact", video.parentElement));
      this.stages[name] = { name, video, labels };
      video.addEventListener("ended", () => this.hold());
      video.parentElement.querySelector(".replay").addEventListener("click", () => {
        this.held = false;
        this.play();
      });
    }
    this.stage = this.stages.process;
  }

  // Follows the dialog: closed, or on the stage it shows, from where the last one was, or
  // from the start if that was the end.
  update() {
    cancelAnimationFrame(this.drawing);
    this.pause();
    const stage = this.stages[this.dialog.dataset.stage];
    if (!this.dialog.open || !stage) return;
    const { ended, currentTime } = this.stage.video;
    if (ended) this.held = false;
    stage.video.currentTime = ended ? 0 : currentTime;
    this.stage = stage;
    if (!this.held) this.play();
    this.draw();
  }

  build(parent) {
    make("p", "hint", parent, "Click a step or drag along the bar. Pick a finger to follow its contact.");
    const count = this.steps.length;
    this.bar = make("div", "bar", parent);
    const line = make("div", "line", this.bar);
    line.style.left = line.style.right = `${50 / count}%`;
    this.done = make("div", "done", this.bar);
    this.done.style.left = `${50 / count}%`;
    this.head = make("div", "head", this.bar);
    this.marks = this.steps.map((step, k) => {
      const chips = this.contacts
        .map((c, i) => `<i data-state="${step.contacts[i]}">${step.contacts[i] ? c.letter : ""}</i>`)
        .join("");
      const mark = make("button", `step ${step.kind}`, this.bar, `${step.name}<span class="chips">${chips}</span>`);
      // A click from the keyboard; the pointer's are the bar's.
      mark.addEventListener("click", (event) => event.detail === 0 && this.show(k));
      return mark;
    });
    const told = make("div", "told", parent);
    this.button = make("button", "play", told);
    this.button.addEventListener("click", () => {
      this.held = !this.held;
      this.held ? this.pause() : this.play();
    });
    this.text = make("p", "", told);
    const row = make("div", "fingers", parent);
    this.fingers = this.contacts.map((contact, i) => {
      const finger = make("button", "", row, contact.name);
      finger.addEventListener("pointerenter", () => (this.followed = i));
      finger.addEventListener("pointerleave", () => (this.followed = null));
      finger.addEventListener("click", () => (this.pinned = this.pinned === i ? null : i));
      return finger;
    });
    make("span", "key", row, '<b data-state="2"></b>new contact<b data-state="1"></b>kept from the step before');
    this.drag();
  }

  // Along the bar: a press on a step shows it, a drag moves through the motion.
  drag() {
    const at = (event) => {
      const box = this.bar.getBoundingClientRect();
      const place = ((event.clientX - box.left) / box.width) * this.steps.length - 0.5;
      return Math.min(Math.max(place, 0), this.steps.length - 1);
    };
    let from = null;
    this.bar.addEventListener("pointerdown", (event) => {
      from = event.clientX;
      this.moved = false;
      this.bar.setPointerCapture(event.pointerId);
    });
    this.bar.addEventListener("pointermove", (event) => {
      if (from === null || (!this.moved && Math.abs(event.clientX - from) < 5)) return;
      this.moved = true;
      this.hold();
      this.seek(this.timeAt(at(event)));
    });
    this.bar.addEventListener("pointerup", (event) => {
      if (!this.moved) this.show(Math.round(at(event)));
      from = null;
    });
    this.bar.addEventListener("pointercancel", () => (from = null));
  }

  // How far along the steps the time `t` is, in steps, and back.
  placeAt(t) {
    const k = this.steps.findIndex((step) => t < step.time);
    if (k < 1) return k ? this.steps.length - 1 : 0; // past the last, or before the first
    const from = this.steps[k - 1].time;
    return k - 1 + (t - from) / (this.steps[k].time - from);
  }
  timeAt(place) {
    const k = Math.min(Math.floor(place), this.steps.length - 2);
    const from = this.steps[k].time;
    return from + (place - k) * (this.steps[k + 1].time - from);
  }

  show(k) {
    this.hold();
    this.seek(this.steps[k].time);
  }
  hold() {
    this.held = true;
    this.pause();
  }
  seek(t) {
    this.stage.video.currentTime = t;
  }
  play() {
    this.stage.video.play();
    this.button.innerHTML = ICONS.pause;
    this.button.ariaLabel = "Pause";
  }
  pause() {
    this.stage.video.pause();
    this.button.innerHTML = ICONS.play;
    this.button.ariaLabel = "Play";
  }

  draw() {
    const { name, video, labels } = this.stage;
    const t = video.currentTime;
    const place = this.placeAt(t);
    const count = this.steps.length;
    this.done.style.width = `${(100 * place) / count}%`;
    this.head.style.left = `${(100 * (place + 0.5)) / count}%`;
    // The step being moved to.
    const current = Math.ceil(place - 0.01);
    this.marks.forEach((mark, k) => {
      mark.classList.toggle("passed", k <= place + 0.01);
      mark.classList.toggle("current", k === current);
    });
    if (this.told !== current) this.text.textContent = this.steps[(this.told = current)].text;
    const frame = Math.min(Math.floor(t * this.fps + 0.01), this.contacts[0].state.length - 1);
    const followed = this.followed ?? this.pinned;
    this.contacts.forEach((contact, i) => {
      const state = contact.state[frame];
      this.fingers[i].dataset.state = state;
      this.fingers[i].classList.toggle("followed", i === followed);
      this.label(labels[i], contact[name][frame], contact, state, i === followed);
    });
    this.drawing = requestAnimationFrame(() => this.draw());
  }

  // On the process a letter on every pin that is seen; on both, the name of the finger followed.
  label(element, place, contact, state, followed) {
    element.hidden = !place || !(place[2] || followed);
    if (element.hidden) return;
    element.style.left = `${place[0] / 10}%`;
    element.style.top = `${place[1] / 10}%`;
    element.dataset.state = state;
    element.classList.toggle("followed", followed);
    element.textContent = followed ? contact.name : contact.letter;
  }
}

// A task's data and its two short videos are fetched when one is first opened: whole, so that
// dragging along the bar never waits for the network.
const AV1 = document.createElement("video").canPlayType('video/mp4; codecs="av01.0.08M.08"');
const loaded = async (dialog) => {
  const data = fetch(`videos/process/${dialog.dataset.task}.json`).then((response) => response.json());
  await Promise.all(
    [...dialog.querySelectorAll("video.stepped")].map(async (video) => {
      const response = await fetch(`${video.dataset.stepped}${AV1 ? ".av1" : ""}.mp4`);
      video.src = URL.createObjectURL(await response.blob());
    }),
  );
  return new Walk(dialog, await data);
};

const walks = {}; // by task, once asked for
const dialogs = document.querySelectorAll("dialog");

const follow = async () => {
  const [task, stage] = location.hash.slice(1).split("-");
  dialogs.forEach((dialog) => dialog.dataset.task !== task && dialog.close());
  const dialog = document.querySelector(`dialog[data-task="${task}"]`);
  if (!dialog) return;
  document.querySelector(`[data-panel="${task}"]`).click();
  dialog.dataset.stage = stage;
  dialog.querySelectorAll("nav a").forEach((link) => (link.ariaCurrent = link.hash === location.hash));
  if (!dialog.open) dialog.showModal();
  if (stage !== "policy") walks[task] ??= loaded(dialog);
  (await walks[task])?.update();
};

dialogs.forEach((dialog) => {
  const { task } = dialog.dataset;
  dialog.addEventListener("close", async () => {
    if (location.hash.startsWith(`#${task}-`)) history.replaceState(null, "", location.pathname);
    (await walks[task])?.update();
  });
  dialog.querySelector(".close").addEventListener("click", () => dialog.close());
  // The dialog's own box is the backdrop's: its content is all in .sheet.
  dialog.addEventListener("click", (event) => event.target === dialog && dialog.close());
});
addEventListener("hashchange", follow);
follow();
