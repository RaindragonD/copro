// The wall of simulated tasks, from videos/tasks/tasks.json (each task's group, title and
// strategy): a picture each, and one player for the one picked. Nothing is fetched until the
// section is near the screen.
const GROUPS = { in_hand: "In-hand manipulation", tool_use: "Tool use", grasping: "Functional grasping" };
const player = document.getElementById("player");

const pick = (task, button) => {
  document.querySelector("#wall [aria-pressed=true]")?.setAttribute("aria-pressed", "false");
  button.ariaPressed = "true";
  player.poster = `videos/tasks/${task.name}.jpg`;
  player.src = `videos/tasks/${task.name}${AV1 ? ".av1" : ""}.mp4`;
  document.getElementById("player-title").textContent = task.title;
  const group = document.getElementById("player-group");
  group.textContent = GROUPS[task.group];
  group.className = task.group;
  document.getElementById("player-strategy").textContent = task.strategy;
};

const near = new IntersectionObserver(
  async ([entry]) => {
    if (!entry.isIntersecting) return;
    near.disconnect();
    const response = await fetch("videos/tasks/tasks.json");
    const found = await response.json();
    for (const [group, name] of Object.entries(GROUPS)) {
      const row = make("div", "row", make("div", group, document.getElementById("wall"), `<h3>${name}</h3>`));
      for (const task of found.filter((one) => one.group === group)) {
        const button = make("button", "", row, `<img src="videos/tasks/${task.name}.jpg" width="352" height="304" alt="${task.title}">`);
        button.title = task.title;
        button.addEventListener("click", () => {
          pick(task, button);
          player.play();
        });
      }
    }
    pick(found.find((task) => task.name === "plate_bamboo"), document.querySelector("#wall button:has([src*=plate_bamboo])"));
    playback.observe(player);
  },
  { rootMargin: "600px" },
);
near.observe(document.getElementById("tasks"));
