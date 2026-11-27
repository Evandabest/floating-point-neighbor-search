/* Render the verified Python results. Camera arithmetic never feeds search arithmetic. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const data = window.PRECISION_SCENARIOS;
  if (!data || data.cases.length !== 31) {
    $("outcome-title").textContent = "Experiment data could not load.";
    $("outcome-description").textContent = "Keep index.html, scene.js, styles.css, and scenarios.js in the same folder, then reopen index.html.";
    return;
  }
  const specs = {
    expanded32: { formula: "‖q‖² + ‖x‖² − 2(q · x)", description: "Norms, products, and sums use float32. Large terms can cancel, leaving inaccurate small distances." },
    direct32: { formula: "Σᵢ (qᵢ − xᵢ)²", description: "Subtract coordinates first, then square and sum in float32. The inputs are the same stored values." },
    centered_expanded32: { formula: "‖q − c‖² + ‖x − c‖² − 2((q − c) · (x − c))", description: "Remove the common offset after storage, then use the expanded formula in float32." },
    expanded64_on_stored32: { formula: "‖q‖² + ‖x‖² − 2(q · x)", description: "Widen stored float32 inputs before products and sums. Intermediate arithmetic uses float64." },
  };
  const params = new URLSearchParams(location.search);
  const requested = params.has("offset") ? Number(params.get("offset")) : 16;
  const state = {
    exponent: Number.isInteger(requested) && requested >= 0 && requested <= 30 ? requested : 16,
    method: Object.hasOwn(specs, params.get("method")) ? params.get("method") : "expanded32",
    ideal: params.get("ideal") !== "0", yaw: .65, pitch: .46, zoom: 1,
  };
  const canvas = $("scene");
  const context = canvas.getContext("2d");
  let width = 1, height = 1, scheduled = false, drag = null, hitTargets = [];
  const colors = { query: "#f3cf81", exact: "#72d7b9", chosen: "#f59a83", other: "#a5bacb" };
  const tooltip = document.createElement("div");
  tooltip.className = "point-tooltip";
  tooltip.hidden = true;
  canvas.parentElement.append(tooltip);
  const current = () => data.cases[state.exponent];
  const number = (value) => {
    if (Object.is(value, -0) || value === 0) return "0";
    return Number.isInteger(value) && Math.abs(value) < 1e12 ? value.toLocaleString("en-US") : Number(value.toPrecision(8)).toString();
  };
  const candidateNames = (ids) => ids.map((i) => `P${i}`).join(", ");
  const samePoint = (a, b) => a.every((n, i) => n === b[i]);
  function update() {
    const example = current(), result = example.modes[state.method];
    $("offset").value = String(state.exponent);
    $("offset").setAttribute("aria-valuetext", `2 to the power ${state.exponent}, or ${number(2 ** state.exponent)}`);
    $("power").replaceChildren(document.createTextNode("2"));
    const sup = document.createElement("sup"); sup.textContent = String(state.exponent); $("power").append(sup);
    $("query-coordinate").textContent = number(2 ** state.exponent);
    $("formula").textContent = specs[state.method].formula;
    $("formula").classList.toggle("long-formula", state.method === "centered_expanded32");
    $("method-description").textContent = specs[state.method].description;
    document.querySelectorAll("input[name=method]").forEach((input) => { input.checked = input.value === state.method; });
    document.querySelectorAll("[data-preset]").forEach((button) => button.setAttribute("aria-pressed", String(Number(button.dataset.preset) === state.exponent)));
    $("show-ideal").checked = state.ideal;
    const ties = result.computed_minimum_ids.length;
    let title, description, tone;
    if (!result.correct_stored) {
      title = "The wrong neighbor wins."; tone = "error";
      description = ties > 1
        ? `The calculation ties ${ties} candidates at ${number(result.squared_distances[result.selected_id])}. It picks P${result.selected_id}, although the exact stored nearest is ${candidateNames(example.stored_nearest_ids)}.`
        : `The calculation selects P${result.selected_id}. The exact nearest in the stored inputs is ${candidateNames(example.stored_nearest_ids)}.`;
    } else if (!result.correct_ideal) {
      title = "The input lost detail."; tone = "storage";
      description = `The stored geometry no longer preserves the original answer. ${example.stored_nearest_ids.length} candidate${example.stored_nearest_ids.length === 1 ? " has" : "s have"} the exact stored minimum. Later arithmetic cannot restore the discarded positions.`;
    } else if (ties > example.stored_nearest_ids.length) {
      title = "Right choice, rounded ties."; tone = "storage";
      description = `The selected ID is correct, but the calculation ties ${ties} candidates. The exact stored inputs distinguish the nearest neighbor.`;
    } else {
      title = "The nearest is preserved."; tone = "success";
      description = `The calculation selects P${result.selected_id}, matching the exact reference. Compare another calculation or increase the common offset.`;
    }
    $("outcome").dataset.tone = tone;
    $("outcome-title").textContent = title;
    $("outcome-description").textContent = description;
    $("selected-id").textContent = `P${result.selected_id}`;
    $("nearest-id").textContent = candidateNames(example.ideal_nearest_ids);
    $("tie-count").textContent = String(ties);
    for (const [id, correct, label] of [["stored-status", result.correct_stored, "Stored reference"], ["ideal-status", result.correct_ideal, "Original ideal reference"]]) {
      $(id).dataset.correct = String(correct);
      $(id).textContent = `${label}: ${correct ? "correct" : "wrong"}`;
    }
    const rows = [];
    example.original_database.forEach((_, id) => {
      const row = document.createElement("tr");
      row.dataset.selected = String(id === result.selected_id);
      row.dataset.nearest = String(example.ideal_nearest_ids.includes(id));
      const first = document.createElement("th"); first.scope = "row";
      const label = document.createElement("span"); label.className = "candidate-label"; label.textContent = `P${id}`;
      if (id === result.selected_id) { const tag = document.createElement("small"); tag.className = "chosen"; tag.textContent = "selected"; label.append(tag); }
      if (example.ideal_nearest_ids.includes(id)) { const tag = document.createElement("small"); tag.textContent = "ideal nearest"; label.append(tag); }
      first.append(label); row.append(first);
      [example.exact_ideal_squared_distances[id], example.exact_stored_squared_distances[id], number(result.squared_distances[id])].forEach((value, column) => {
        const td = document.createElement("td"); td.textContent = value;
        if (column === 2 && result.squared_distances[id] < 0) td.className = "number-negative";
        row.append(td);
      });
      rows.push(row);
    });
    $("distance-rows").replaceChildren(...rows);
    $("scene-summary").textContent = `Query Q and six candidates in three dimensions. Selected neighbor P${result.selected_id}; exact ideal nearest ${candidateNames(example.ideal_nearest_ids)}. ${description}`;
    $("engine-info").textContent = `The 31 scale settings were generated using NumPy ${data.numpy_version}. Exact references use arbitrary-precision integer arithmetic on the stored binary coordinates. The browser renders the saved results without repeating the search calculation.`;
    try {
      const url = new URL(location.href);
      url.searchParams.set("offset", String(state.exponent)); url.searchParams.set("method", state.method); url.searchParams.set("ideal", state.ideal ? "1" : "0");
      history.replaceState(null, "", url);
    } catch (_) { /* Some file URL environments disallow replacing history. */ }
    tooltip.hidden = true;
    requestDraw();
  }
  function project(point) {
    const cy = Math.cos(state.yaw), sy = Math.sin(state.yaw), cp = Math.cos(state.pitch), sp = Math.sin(state.pitch);
    const x = cy * point[0] - sy * point[2];
    const z = sy * point[0] + cy * point[2];
    const y = cp * point[1] - sp * z;
    const depth = 12 + sp * point[1] + cp * z;
    const focal = Math.min(width, height) * 1.55 * state.zoom;
    return { x: width * .5 + x * focal / depth, y: height * .49 - y * focal / depth, depth, scale: 12 / depth };
  }
  function line(a, b, color, weight = 1, dash = []) {
    const p = project(a), q = project(b);
    context.beginPath(); context.moveTo(p.x, p.y); context.lineTo(q.x, q.y);
    context.strokeStyle = color; context.lineWidth = weight; context.setLineDash(dash); context.stroke(); context.setLineDash([]);
  }
  function textLabel(text, p, color, x = 15, y = -13, centered = false) {
    context.font = '500 14px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif';
    const w = context.measureText(text).width;
    if (centered) x = -w / 2;
    context.fillStyle = "rgba(23,38,51,.94)";
    context.fillRect(p.x + x - 5, p.y + y - 12, w + 10, 22);
    context.fillStyle = color; context.fillText(text, p.x + x, p.y + y + 3);
  }
  function drawPoint(position, color, radius, label, exact, selected, ghost = false, labelY = -13) {
    const point = project(position), r = radius * Math.max(.75, Math.min(1.4, point.scale));
    if (ghost) {
      context.beginPath(); context.arc(point.x, point.y, r + 2, 0, 2 * Math.PI);
      context.setLineDash([4, 4]); context.lineWidth = 1.8; context.strokeStyle = color; context.stroke(); context.setLineDash([]);
    } else {
      context.fillStyle = color;
      context.beginPath(); context.arc(point.x, point.y, r, 0, 2 * Math.PI); context.fill();
      context.strokeStyle = "#172633"; context.lineWidth = 2; context.stroke();
      if (exact || selected) {
        context.strokeStyle = exact ? colors.exact : colors.chosen; context.lineWidth = 1.5;
        context.beginPath(); context.arc(point.x, point.y, r + 4, 0, Math.PI * 2); context.stroke();
      }
    }
    textLabel(label, point, ghost ? "#bdcbd5" : color, 15, labelY, label.startsWith("Q +"));
    hitTargets.push({ x: point.x, y: point.y, radius: r + 13, label, position, ghost });
  }
  function draw() {
    scheduled = false;
    context.clearRect(0, 0, width, height);
    const example = current(), result = example.modes[state.method], points = example.display_stored_database_local;
    hitTargets = [];
    for (let i = -4; i <= 4; i++) {
      line([i, -2.75, -4], [i, -2.75, 4], "rgba(165,186,203,.13)");
      line([-4, -2.75, i], [4, -2.75, i], "rgba(165,186,203,.13)");
    }
    const origin = [0, 0, 0];
    for (const [axis, end] of [["x", [4.3, 0, 0]], ["y", [0, 3.5, 0]], ["z", [0, 0, 4.3]]]) {
      line(origin, end, "rgba(165,186,203,.45)", 1, [4, 5]);
      textLabel(axis, project(end), "#b6c4cf", 2, 0);
    }
    const ghosts = example.display_ideal_database_local.map((position, id) => ({ position, id })).filter(({ position, id }) => !samePoint(position, points[id]));
    if (state.ideal) {
      for (const ghost of ghosts) line(points[ghost.id], ghost.position, "rgba(165,186,203,.55)", 1, [3, 5]);
      if (ghosts.some((g) => example.ideal_nearest_ids.includes(g.id))) line(origin, example.display_ideal_database_local[example.ideal_nearest_ids[0]], colors.exact, 2, [5, 6]);
    }
    for (const id of example.ideal_nearest_ids) {
      if (samePoint(example.display_ideal_database_local[id], points[id])) line(origin, points[id], colors.exact, 3, [5, 5]);
    }
    line(origin, points[result.selected_id], colors.chosen, 2.2);
    const groups = new Map();
    points.forEach((position, id) => {
      const key = position.join(",");
      if (!groups.has(key)) groups.set(key, { position, ids: [] });
      groups.get(key).ids.push(id);
    });
    const objects = [];
    if (state.ideal) ghosts.forEach(({ position, id }) => objects.push({ position, ghost: true, id }));
    for (const group of groups.values()) objects.push({ ...group, ghost: false });
    objects.push({ position: origin, query: true });
    objects.sort((a, b) => project(b.position).depth - project(a.position).depth);
    const atQuery = groups.get("0,0,0");
    for (const object of objects) {
      if (object.query) {
        drawPoint(origin, colors.query, 11, atQuery ? `Q + ${atQuery.ids.length} candidate${atQuery.ids.length === 1 ? "" : "s"}` : "Q", false, Boolean(atQuery && atQuery.ids.includes(result.selected_id)), false, atQuery ? -36 : -13);
      } else if (object.ghost) {
        drawPoint(object.position, example.ideal_nearest_ids.includes(object.id) ? colors.exact : "#a5bacb", 7, `P${object.id} ideal`, false, false, true);
      } else if (!samePoint(object.position, origin)) {
        const selected = object.ids.includes(result.selected_id), exact = object.ids.some((id) => example.ideal_nearest_ids.includes(id) && samePoint(points[id], example.display_ideal_database_local[id]));
        const label = object.ids.map((id) => `P${id}`).join(" / ");
        drawPoint(object.position, selected ? colors.chosen : exact ? colors.exact : colors.other, selected ? 10 : 8, label, exact, selected);
      }
    }
  }
  function requestDraw() {
    $("zoom-in").disabled = state.zoom >= 2;
    $("zoom-out").disabled = state.zoom <= .6;
    if (!scheduled) { scheduled = true; requestAnimationFrame(draw); }
  }
  function resize() {
    const rect = canvas.getBoundingClientRect(), ratio = Math.min(devicePixelRatio || 1, 2);
    width = rect.width; height = rect.height;
    canvas.width = Math.round(width * ratio); canvas.height = Math.round(height * ratio);
    context.setTransform(ratio, 0, 0, ratio, 0, 0);
    requestDraw();
  }
  function resetView() { state.yaw = .65; state.pitch = .46; state.zoom = 1; tooltip.hidden = true; requestDraw(); }
  function hover(event) {
    const rect = canvas.getBoundingClientRect();
    const x = event.clientX - rect.left, y = event.clientY - rect.top;
    const target = [...hitTargets].reverse().find((p) => Math.hypot(x - p.x, y - p.y) < p.radius);
    if (!target) { tooltip.hidden = true; return; }
    tooltip.textContent = `${target.label} · local (${target.position.join(", ")})${target.ghost ? " · ideal position" : ""}`;
    tooltip.style.left = `${Math.max(8, Math.min(x + 14, width - 260))}px`;
    tooltip.style.top = `${Math.max(8, y - 45)}px`;
    tooltip.hidden = false;
  }
  canvas.addEventListener("pointerdown", (event) => { drag = { x: event.clientX, y: event.clientY, moved: false }; canvas.setPointerCapture(event.pointerId); tooltip.hidden = true; });
  canvas.addEventListener("pointermove", (event) => {
    if (!drag) { hover(event); return; }
    const dx = event.clientX - drag.x, dy = event.clientY - drag.y;
    if (Math.abs(dx) + Math.abs(dy) > 1) drag.moved = true;
    state.yaw += dx * .008; state.pitch = Math.max(-1.2, Math.min(1.2, state.pitch + dy * .008));
    drag.x = event.clientX; drag.y = event.clientY; requestDraw();
  });
  canvas.addEventListener("pointerup", (event) => { const clicked = drag && !drag.moved; drag = null; if (canvas.hasPointerCapture(event.pointerId)) canvas.releasePointerCapture(event.pointerId); if (clicked) hover(event); });
  canvas.addEventListener("pointercancel", () => { drag = null; });
  canvas.addEventListener("pointerleave", () => { if (!drag) tooltip.hidden = true; });
  canvas.addEventListener("wheel", (event) => { event.preventDefault(); state.zoom = Math.max(.6, Math.min(2, state.zoom * Math.exp(-event.deltaY * .001))); tooltip.hidden = true; requestDraw(); }, { passive: false });
  canvas.addEventListener("keydown", (event) => {
    const moves = { ArrowLeft: [-.12, 0], ArrowRight: [.12, 0], ArrowUp: [0, -.1], ArrowDown: [0, .1] };
    if (moves[event.key]) { event.preventDefault(); state.yaw += moves[event.key][0]; state.pitch = Math.max(-1.2, Math.min(1.2, state.pitch + moves[event.key][1])); }
    else if (event.key === "Home") { event.preventDefault(); resetView(); }
    else if (["+", "=", "-", "_"].includes(event.key)) { event.preventDefault(); state.zoom = Math.max(.6, Math.min(2, state.zoom + (["+", "="].includes(event.key) ? .1 : -.1))); }
    else return;
    requestDraw();
  });
  $("reset-view").addEventListener("click", resetView);
  $("zoom-in").addEventListener("click", () => { state.zoom = Math.min(2, state.zoom + .15); requestDraw(); });
  $("zoom-out").addEventListener("click", () => { state.zoom = Math.max(.6, state.zoom - .15); requestDraw(); });
  $("offset").addEventListener("input", (event) => { state.exponent = Number(event.target.value); update(); });
  document.querySelectorAll("input[name=method]").forEach((input) => input.addEventListener("change", () => { state.method = input.value; update(); }));
  document.querySelectorAll("[data-preset]").forEach((button) => button.addEventListener("click", () => { state.exponent = Number(button.dataset.preset); update(); }));
  $("show-ideal").addEventListener("change", (event) => { state.ideal = event.target.checked; update(); });
  $("download-case").addEventListener("click", () => {
    const payload = { ...current(), selected_method: state.method };
    const url = URL.createObjectURL(new Blob([JSON.stringify(payload, null, 2) + "\n"], { type: "application/json" }));
    const link = document.createElement("a"); link.href = url; link.download = `precision-3d-offset-${state.exponent}.json`; link.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
  });
  new ResizeObserver(resize).observe(canvas.parentElement);
  update(); resize();
})();
