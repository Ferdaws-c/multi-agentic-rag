const welcome = document.querySelector("#welcome");
const workspace = document.querySelector("#workspace");
const chatView = document.querySelector("#chat-view");
const libraryView = document.querySelector("#library-view");
const workspaceTitle = document.querySelector("#workspace-title");
const workspaceMode = document.querySelector("#workspace-mode");
const libraryNav = document.querySelector("#library-nav");
const chatNav = document.querySelector("#chat-nav");
const start = document.querySelector("#start");
const canvas = document.querySelector("#stars");
let context;
try {
  context = canvas.getContext("2d");
} catch (error) {
  console.warn("Space could not animate the stars.", error);
}
const planetCanvas = document.querySelector("#planet-surface");
const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
const sidebar = document.querySelector("#sidebar");
const menu = document.querySelector("#menu");

const stars = Array.from({ length: 72 }, () => ({
  x: Math.random(),
  y: Math.random(),
  radius: .45 + Math.random() * .9,
  phase: Math.random() * Math.PI * 2,
  speed: .22 + Math.random() * .54,
}));

let width = 0;
let height = 0;
let starFrame = 0;
let skyTime = 0;
let lastFrameTime = 0;
let transitionTimer = 0;
let drawPlanet = null;
let planetStarted = false;
let lastPlanetFrame = -Infinity;

async function startPlanet() {
  if (planetStarted || reduceMotion.matches || welcome.hidden) return;
  planetStarted = true;
  try {
    const { createPlanetRenderer } = await import("./planet.js");
    drawPlanet = await createPlanetRenderer(planetCanvas);
  } catch (error) {
    console.warn("Space could not animate the planet. The still artwork is available.", error);
  }
}

function paintSky(time) {
  if (welcome.hidden) return;
  if (lastFrameTime && !reduceMotion.matches) skyTime += Math.min(50, time - lastFrameTime);
  lastFrameTime = time;
  if (context) {
    context.clearRect(0, 0, width, height);
    const seconds = skyTime / 1000;

    for (const star of stars) {
      const x = star.x * width;
      const y = star.y * height;
      const opacity = (.22 + .25 * (1 + Math.sin(star.phase + seconds * star.speed))) * (1 - star.y ** 3);
      context.fillStyle = `rgba(242, 201, 240, ${opacity})`;
      context.beginPath();
      context.arc(x, y, star.radius, 0, Math.PI * 2);
      context.fill();
    }
  }

  if (!reduceMotion.matches) {
    if (drawPlanet && skyTime - lastPlanetFrame >= 32) {
      drawPlanet(skyTime);
      lastPlanetFrame = skyTime;
    }
    starFrame = requestAnimationFrame(paintSky);
  }
}

function resizeSky() {
  if (welcome.hidden) return;
  void startPlanet();
  const scale = Math.min(window.devicePixelRatio || 1, 2);
  width = canvas.clientWidth;
  height = canvas.clientHeight;
  if (!width || !height) return;
  canvas.width = Math.round(width * scale);
  canvas.height = Math.round(height * scale);
  context?.setTransform(scale, 0, 0, scale, 0, 0);
  cancelAnimationFrame(starFrame);
  lastFrameTime = 0;
  paintSky(performance.now());
}

function setMenu(open) {
  sidebar.classList.toggle("is-open", open);
  menu.setAttribute("aria-expanded", String(open));
  menu.setAttribute("aria-label", open ? "Hide workspace navigation" : "Show workspace navigation");
}

let chatModule;
let libraryModule;

function loadChat() {
  chatModule ??= import("./chat-ui.js").then(({ createChat }) => createChat(icon, {
    openChat: () => navigate("#chat"),
    openDocument: filename => openLibrary(library => library.openDocument(filename)),
    openSource: id => openLibrary(library => library.openSource(id)),
  })).catch(error => {
    chatModule = null;
    throw error;
  });
  return chatModule;
}

function loadLibrary() {
  libraryModule ??= import("./library.js").then(({ createLibrary }) => createLibrary(icon)).catch(error => {
    libraryModule = null;
    throw error;
  });
  return libraryModule;
}

function startupError(section, error) {
  console.error("Space could not start " + section, error);
  document.querySelector(section === "Library" ? "#library-status" : "#chat-feedback").textContent =
    section + " could not load. Reload Space to try again.";
}

function openLibrary(open) {
  navigate("#library");
  void loadLibrary().then(open).catch(error => startupError("Library", error));
}

function showRoute(animate = false) {
  const inLibrary = location.hash === "#library";
  const inWorkspace = inLibrary || location.hash === "#chat";
  clearTimeout(transitionTimer);
  welcome.classList.remove("departing");
  const changed = welcome.hidden !== inWorkspace
    || (inWorkspace && libraryView.hidden === inLibrary);
  welcome.hidden = inWorkspace;
  workspace.hidden = !inWorkspace;
  libraryView.hidden = !inLibrary;
  chatView.hidden = inLibrary;
  workspace.classList.toggle("appearing", inWorkspace && animate && !reduceMotion.matches);
  setMenu(false);

  workspaceTitle.textContent = inLibrary ? "Library" : "Research chat";
  workspaceMode.textContent = "Local workspace";
  document.querySelector("#chat-settings").hidden = inLibrary;
  const activeLink = inLibrary ? libraryNav : chatNav;
  const inactiveLink = inLibrary ? chatNav : libraryNav;
  activeLink.setAttribute("aria-current", "page");
  inactiveLink.removeAttribute("aria-current");

  if (inWorkspace) {
    cancelAnimationFrame(starFrame);
    void loadChat().then(chat => {
      if (location.hash === "#chat" && !inLibrary && (changed || animate)) chat.focus();
      return chat.activate();
    }).catch(error => startupError("Chat", error));
    if (inLibrary) {
      if (changed || animate) document.querySelector("#library-heading").focus({ preventScroll: true });
      void loadLibrary().then(library => library.activate()).catch(error => startupError("Library", error));
    }
  } else {
    resizeSky();
    if (changed) start.focus({ preventScroll: true });
  }
}

function navigate(hash, animate = false) {
  if (location.hash !== hash) history.pushState(null, "", hash);
  showRoute(animate);
}

function icon(name) {
  const namespace = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(namespace, "svg");
  const use = document.createElementNS(namespace, "use");
  svg.setAttribute("aria-hidden", "true");
  use.setAttribute("href", `#icon-${name}`);
  svg.append(use);
  return svg;
}

start.addEventListener("click", event => {
  if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
  event.preventDefault();
  if (welcome.classList.contains("departing")) return;

  const enter = () => navigate("#chat", true);

  if (reduceMotion.matches) {
    enter();
  } else {
    welcome.classList.add("departing");
    transitionTimer = setTimeout(enter, 520);
  }
});

reduceMotion.addEventListener("change", resizeSky);
window.addEventListener("resize", resizeSky);
window.addEventListener("hashchange", () => showRoute());
window.addEventListener("popstate", () => showRoute());

document.querySelector("#new-chat").addEventListener("click", () => {
  navigate("#chat");
  void loadChat().then(chat => chat.reset()).catch(error => startupError("Chat", error));
});
menu.addEventListener("click", () => setMenu(menu.getAttribute("aria-expanded") !== "true"));
document.addEventListener("keydown", event => {
  if (event.key === "Escape" && !document.querySelector("dialog[open]") && sidebar.classList.contains("is-open")) {
    setMenu(false);
    menu.focus();
  }
});
showRoute();
