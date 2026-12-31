const screenEl = document.querySelector("main");
const defaults = {
  day: false,
  size: 80,
  opacity: 10,
  boot: false,
  video: "YouTube",
  enabled: true,
  wake: true,
  wheel: true,
  overlay: true,
  permission: true,
  record: true,
  maps: "Google Maps",
  music: "Spotify",
  x: 1144,
  y: 312,
};
let prefs = { ...defaults };
try {
  Object.assign(prefs, JSON.parse(localStorage.driveDemo));
} catch {}
function save() {
  try {
    localStorage.driveDemo = JSON.stringify(prefs);
  } catch {}
}
let view = "home",
  state = "idle",
  track = 0,
  playing = false,
  dest = "",
  timer,
  result = "",
  scale;
const tracks = [
  ["Chuyến đi đầu tiên", "Mây Trắng"],
  ["Qua miền nắng", "Hạ Lam"],
  ["Phố sau mưa", "Nam Phong"],
];
const icon = (name, size = 26) =>
  `<svg aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">${icons[name]}</svg>`;
const btn = (action, label, name, cls = "round", size = 26) =>
  `<button class="${cls}" data-do="${action}" aria-label="${label}" title="${label}">${icon(name, size)}</button>`;
function streets(big = false) {
  const end = dest === "Trạm xăng" ? 315 : 408;
  return `<svg class="streets" viewBox="0 0 514 258" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
  <defs><pattern id="blocks" width="84" height="72" patternUnits="userSpaceOnUse" patternTransform="rotate(-26)">
  <rect width="84" height="72" fill="var(--land)"/><path d="M0 0H84V72H0Z M0 28H84 M44 0V28 M28 28V72 M59 28V72" stroke="var(--road)" stroke-width="2.5" fill="none"/></pattern></defs>
  <rect width="514" height="258" fill="url(#blocks)"/>
  <path fill="var(--park)" d="M234 38l48 -23 24 49 -48 23zM400 194l44 -21 20 42 -44 21zM115 120l51 -25 32 65 -51 25z"/>
  <path d="M370 -20C385 60 512 40 491 125S475 229 540 246" fill="none" stroke="var(--river)" stroke-width="32"/>
  <g fill="none" stroke="var(--road)" stroke-width="7"><path d="M0 238L515 -13M96 270L525 61M165 -10L301 270M276 -10L415 270M0 26L250 183L520 165M423 0L369 260M0 165L514 123"/></g>
  <g font-size="8" font-weight="600" fill="var(--fg)" stroke="var(--land)" stroke-width="2.5" paint-order="stroke">
  <text transform="translate(210 126) rotate(-26)">Điện Biên Phủ</text><text transform="translate(357 209) rotate(-4)">Lê Duẩn</text>
  <text transform="translate(307 33) rotate(63)">Hai Bà Trưng</text>${big ? '<text x="142" y="177">Quận 3</text><text x="228" y="219">Quận 1</text>' : ""}</g>
  <g opacity="${dest ? 1 : big ? 0 : 0.94}"><path d="M304 206L286 169L347 139L338 121L${end} 87" stroke="#053e42" stroke-width="11" fill="none" stroke-linejoin="round"/>
  <path d="M304 206L286 169L347 139L338 121L${end} 87" stroke="var(--accent)" stroke-width="6" fill="none" stroke-linejoin="round"/>
  <g transform="translate(${end} 87)"><path d="M0 0Q-16 -17 -16 -26A16 16 0 1 1 16 -26Q16 -17 0 0" fill="#ff896b" stroke="#582e2b"/><circle cy="-26" r="6" fill="#fff"/></g></g>
  <circle cx="304" cy="206" r="29" fill="#12d6b142"/><circle cx="304" cy="206" r="16" fill="#0c766c" stroke="white" stroke-width="2"/>
  <path d="M304 195L312 214L304 210L296 214Z" fill="white" transform="rotate(-25 304 206)"/></svg>`;
}
function cover(size) {
  return `<svg class="cover" width="${size}" height="${size}" viewBox="0 0 120 120" style="filter:hue-rotate(${track * 80}deg)" aria-hidden="true">
  <defs><linearGradient id="sky" x2="0" y2="1"><stop stop-color="#655c95"/><stop offset=".45" stop-color="#ff996f"/><stop offset=".68" stop-color="#ffdb91"/><stop offset="1" stop-color="#724166"/></linearGradient></defs>
  <rect width="120" height="120" fill="url(#sky)"/><circle cx="74" cy="51" r="21" fill="#fff1b6"/>
  <path d="M0 43L28 59L39 54L68 67L96 51L120 46V79H0" fill="#b76167"/>
  <path d="M0 49L19 61L27 59L69 76L99 61L120 58V80H0" fill="#693c5b"/>
  <path d="M0 60L45 77L71 81L0 99M120 69L76 81L120 92" fill="#352842"/>
  <path d="M0 73L120 120H0M120 78L0 120H120" fill="#141a2e"/>
  <path d="M72 85Q81 88 61 95T64 120H85Q46 103 66 96T72 85" fill="#ffb086"/></svg>`;
}
let drag,
  moved = false;
screenEl.onpointerdown = (e) => {
  moved = false;
  const mic = e.target.closest(".float");
  if (!mic) return;
  mic.setPointerCapture(e.pointerId);
  drag = { x: e.clientX, y: e.clientY, left: prefs.x, top: prefs.y };
};
screenEl.onpointermove = (e) => {
  if (!drag) return;
  const dx = (e.clientX - drag.x) / scale,
    dy = (e.clientY - drag.y) / scale;
  if (!moved && Math.hypot(dx, dy) < 8) return;
  moved = true;
  prefs.x = Math.max(12, Math.min(1268 - prefs.size, drag.left + dx));
  prefs.y = Math.max(12, Math.min(708 - prefs.size, drag.top + dy));
  position();
};
screenEl.onpointerup = screenEl.onpointercancel = () => {
  if (drag) save();
  drag = null;
};
screenEl.onclick = (e) => {
  const b = e.target.closest("button");
  if (b && !(moved && e.detail)) action(b.dataset.do);
};

let tab = "activation",
  sample = "route";
const samples = {
  route: "Dẫn đường về nhà",
  fuel: "Tìm trạm xăng",
  song: "Phát / tạm dừng nhạc",
  error: "Không nghe rõ",
};
const tabs = {
  activation: ["Trợ lý", "audio-lines"],
  bubble: ["Micro nổi", "mic"],
  apps: ["Ứng dụng mặc định", "list-music"],
  access: ["Quyền và hệ thống", "shield-check"],
};
const ready = () => prefs.enabled && prefs.record;
const floating = () => prefs.enabled && prefs.overlay && prefs.permission;
function status() {
  if (!prefs.enabled)
    return ["mic-off", "Trợ lý đã tắt", "Bật trợ lý để nhận lệnh."];
  if (!prefs.record)
    return ["mic-off", "Cần quyền micro", "Cấp quyền để nhận lệnh."];
  return {
    idle: ["mic", "Sẵn sàng", "Nhận diện tiếng Việt trên thiết bị"],
    listen: [
      "audio-lines",
      "Đang nghe…",
      view === "home" ? "Chọn câu lệnh để mô phỏng" : "Chạm để hủy",
    ],
    busy: ["radio", "Đang xử lý…", "Chạm để hủy"],
    done: ["check", result, ""],
    cancel: ["x", "Đã hủy", ""],
    error: ["triangle-alert", "Chưa nghe rõ", "Chạm để thử lại"],
  }[state];
}
const sw = (k) => `<b class="switch ${prefs[k] ? "on" : ""}"></b>`;
function toggle(k, label, desc, i) {
  return `<button class="setting" role="switch" aria-checked="${prefs[k]}" data-do="${k}"><i>${icon(i, 30)}</i><span>${label}<small>${desc}</small></span>${sw(k)}</button>`;
}
function select(k, label, desc, i, opts) {
  return `<label class="setting"><i>${icon(i, 30)}</i><span>${label}<small>${desc}</small></span><select data-key="${k}">${opts.map((o) => `<option ${prefs[k] === o ? "selected" : ""}>${o}</option>`).join("")}</select></label>`;
}
function slider(key, label, min, max, unit) {
  return `<label class="setting"><span>${label}</span><input type="range" data-key="${key}" min="${min}" max="${max}" step="${key === "size" ? 4 : 5}" value="${prefs[key]}"><output>${prefs[key]}${unit}</output></label>`;
}
function settings() {
  switch (tab) {
    case "activation":
      return (
        toggle(
          "enabled",
          "Bật trợ lý",
          "Nhận lệnh tiếng Việt trên thiết bị",
          "audio-lines",
        ) +
        toggle("wake", "Câu đánh thức", "Gọi trợ lý bằng giọng nói", "radio") +
        toggle(
          "wheel",
          "Phím vô lăng",
          "Dùng nút trợ lý trên xe",
          "steering-wheel",
        )
      );
    case "bubble":
      return (
        toggle(
          "overlay",
          "Hiển thị micro nổi",
          prefs.permission
            ? "Chạm để nói, kéo để di chuyển"
            : "Cần quyền hiển thị trên ứng dụng khác",
          "mic",
        ) +
        slider("size", "Kích thước", 56, 104, " px") +
        slider("opacity", "Độ trong suốt", 0, 80, "%") +
        `<div class="setting"><span>Vị trí<small>Kéo micro khi thử chạy nền</small></span><div class="example">${icon("mic", prefs.size * 0.47)}</div><button class="pill" data-do="restore">${icon("rotate-ccw", 22)}Đặt lại</button></div>`
      );
    case "apps":
      return (
        select("maps", "Bản đồ", "Tìm địa điểm và dẫn đường", "map", [
          "Google Maps",
          "Vietmap Live",
        ]) +
        select("music", "Âm nhạc", "Phát và điều khiển nhạc", "music-2", [
          "Spotify",
          "Nhạc trên máy",
        ]) +
        select("video", "Video", "Mở ứng dụng xem video", "play", [
          "YouTube",
          "VLC",
        ])
      );
    case "access":
      return (
        toggle("record", "Quyền micro", "Cho phép nhận lệnh giọng nói", "mic") +
        toggle(
          "permission",
          "Hiển thị trên ứng dụng khác",
          "Cho phép hiển thị micro nổi",
          "shield-check",
        ) +
        toggle(
          "boot",
          "Khởi động cùng box",
          "Tự mở trợ lý khi bật thiết bị",
          "settings",
        ) +
        `<div class="setting"><span>Phiên bản<small>Quyền và khởi động chỉ được mô phỏng</small></span>Drive · Prototype 1.0</div>`
      );
  }
}
function home() {
  const [, title] = status();
  const testing = ["listen", "busy"].includes(state);
  const nav = Object.entries(tabs)
    .map(
      ([key, [label, i]]) =>
        `<button data-do="${key}" aria-pressed="${key === tab}">${icon(i, 29)}${label}</button>`,
    )
    .join("");
  const choices = Object.entries(samples)
    .map(
      ([key, label], idx) =>
        `<button data-do="${key}" ${state === "busy" ? "disabled" : ""}>${icon(["house", "fuel", "music-2", "mic-off"][idx])}${label}</button>`,
    )
    .join("");
  return `<header><div class="brand"><img alt="" src="signapse_logo_${prefs.day ? "light" : "dark"}.svg"><span>Signapse <em>Drive</em></span></div>
 <span role="status" class="status">${title}</span>
 ${btn("day", prefs.day ? "Chế độ đêm" : "Chế độ ngày", prefs.day ? "moon" : "sun")}
 <button class="pill" data-do="preview">Thử chạy nền ${icon("arrow-up-right", 22)}</button></header>
 <div class="layout"><nav aria-label="Cài đặt">${nav}</nav>
 <section class="config"><div class="heading"><h1>${testing ? "Thử lệnh" : tabs[tab][0]}</h1>
 ${testing ? `<button class="pill" data-do="mic">Hủy</button>` : tab === "activation" && prefs.enabled ? `<button class="primary" data-do="${prefs.record ? "mic" : "access"}">${icon("mic", 23)}${prefs.record ? "Thử lệnh" : "Xem quyền"}</button>` : ""}</div>
 ${testing ? `<div class="choices">${choices}</div>` : `<div class="rows">${settings()}</div>`}</section></div>`;
}
function preview() {
  return `<dialog aria-labelledby="demo"><div class="row"><h2 id="demo">Thử chạy nền</h2>${btn("home", "Đóng", "x")}</div>
 <p>${!floating() ? "Micro nổi đang ẩn. Kiểm tra công tắc trợ lý, micro nổi và quyền hiển thị." : !ready() ? "Micro chưa được cấp quyền." : "Chạm micro để chạy lệnh mẫu. Kéo để đổi vị trí."}</p>
 <label class="row">Lệnh mô phỏng<select data-key="sample">${Object.entries(
   samples,
 )
   .map(
     ([k, v]) =>
       `<option value="${k}" ${sample === k ? "selected" : ""}>${v}</option>`,
   )
   .join("")}</select></label>
 <div class="row"><button class="primary" data-do="map">${icon("map")}${prefs.maps}</button><button class="primary" data-do="music">${icon("music-2")}${prefs.music}</button></div>
 <small>Nhấn Esc hoặc nút quay lại để về màn hình quản lý.</small></dialog>`;
}
function background() {
  const back = btn("home", "Quay lại", "chevron-left");
  const [name, artist] = tracks[track];
  const app =
    view === "map"
      ? `<section class="map">${streets(true)}<div class="info"><div class="row">${back}${prefs.maps}</div>
 <h2>${dest || "Quận 1"}</h2><p>${dest ? (dest === "Nhà" ? "8,4 km · 22 phút" : "1,2 km · 4 phút") : "TP. Hồ Chí Minh"}</p>
 <button class="primary" data-do="${dest ? "stop" : "navigate"}">${icon("navigation")}${dest ? "Dừng dẫn đường" : "Dẫn đường về nhà"}</button></div></section>`
      : `<section class="player"><div class="row">${back}${prefs.music}</div>${cover(390)}<div><p>${playing ? "Đang phát" : "Tạm dừng"}</p><h1>${name}</h1><p>${artist}</p>
 <div class="controls">${btn("prev", "Bài trước", "skip-back", "", 34)}${btn("play", playing ? "Tạm dừng" : "Phát", playing ? "pause" : "play", "primary", 36)}${btn("next", "Bài sau", "skip-forward", "", 34)}</div></div></section>`;
  const [i, title] = status();
  return (
    app +
    (floating()
      ? `<button data-do="mic" aria-label="Micro nổi · ${title}" class="float ${state}" aria-live="polite">${icon(i, prefs.size * 0.47)}</button>`
      : "")
  );
}
function position() {
  screenEl.style.setProperty("--diameter", prefs.size + "px");
  screenEl.style.setProperty("--alpha", 1 - prefs.opacity / 100);
  prefs.x = Math.min(prefs.x, 1268 - prefs.size);
  prefs.y = Math.min(prefs.y, 708 - prefs.size);
  const mic = screenEl.querySelector(".float");
  if (mic)
    Object.assign(mic.style, { left: prefs.x + "px", top: prefs.y + "px" });
}
function render() {
  const focus =
    document.activeElement?.matches(":focus-visible") &&
    document.activeElement.dataset.do;
  screenEl.className = (prefs.day ? "day " : "") + (!ready() ? "off" : "");
  screenEl.innerHTML = view === "home" ? home() : background();
  position();
  if (focus)
    screenEl
      .querySelector('[data-do="' + focus + '"]')
      ?.focus({ preventScroll: true });
}
function reset(next = "idle") {
  clearTimeout(timer);
  state = next;
}
function feedback(next) {
  reset(next);
  timer = setTimeout(() => {
    reset();
    render();
  }, 1800);
}
function run(cmd) {
  reset("busy");
  render();
  timer = setTimeout(() => {
    if (cmd === "error") feedback("error");
    else {
      if (cmd === "song") {
        playing = !playing;
        result = playing ? "Đang phát nhạc" : "Đã tạm dừng";
        view = "music";
      } else {
        dest = cmd === "fuel" ? "Trạm xăng" : "Nhà";
        result = "Đang dẫn đường";
        view = "map";
      }
      feedback("done");
    }
    render();
  }, 1000);
}
function action(a) {
  if (a === "preview") {
    reset();
    render();
    screenEl.insertAdjacentHTML("beforeend", preview());
    const d = screenEl.querySelector("dialog");
    d.oncancel = () => d.remove();
    d.showModal();
    return;
  }
  if (["home", "music", "map"].includes(a)) {
    reset();
    view = a;
  } else if (a in tabs) {
    tab = a;
    reset();
  } else if (typeof prefs[a] === "boolean") {
    prefs[a] = !prefs[a];
    reset();
    save();
  } else if (a === "restore") {
    prefs.x = defaults.x;
    prefs.y = defaults.y;
    save();
    reset();
  } else if (a === "stop" || a === "navigate") {
    dest = a === "stop" ? "" : "Nhà";
    reset();
  } else if (a === "play") {
    playing = !playing;
    reset();
  } else if (a === "next" || a === "prev") {
    track = (track + (a === "next" ? 1 : 2)) % tracks.length;
    playing = true;
    reset();
  } else if (a === "mic") {
    if (!prefs.enabled) return;
    if (!prefs.record) {
      view = "home";
      tab = "access";
    } else if (["listen", "busy"].includes(state)) feedback("cancel");
    else {
      reset("listen");
      if (view !== "home") timer = setTimeout(() => run(sample), 1700);
    }
  } else if (a in samples && state === "listen") return run(a);
  render();
}
screenEl.oninput = (e) => {
  const el = e.target;
  if (el.type !== "range") return;
  prefs[el.dataset.key] = Number(el.value);
  el.nextElementSibling.value =
    el.value + (el.dataset.key === "size" ? " px" : "%");
  position();
  const example = screenEl.querySelector(".example");
  example.innerHTML = icon("mic", prefs.size * 0.47);
};
screenEl.onchange = (e) => {
  const k = e.target.dataset.key;
  if (k === "sample") sample = e.target.value;
  else {
    prefs[k] =
      e.target.type === "range" ? Number(e.target.value) : e.target.value;
    save();
  }
};
window.onkeydown = (e) => {
  if (
    e.repeat ||
    e.altKey ||
    e.ctrlKey ||
    e.metaKey ||
    document.querySelector("dialog[open]") ||
    e.target.matches("select")
  )
    return;
  if (e.key === "Escape") action("home");
  if ((e.code === "KeyW" && prefs.wake) || (e.code === "KeyV" && prefs.wheel)) {
    if (ready() && !["listen", "busy"].includes(state)) action("mic");
  }
};
window.onresize = () => {
  scale = Math.min(innerWidth / 1280, innerHeight / 720);
  screenEl.style.setProperty("--scale", scale);
};
window.onresize();
render();
