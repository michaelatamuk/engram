const $ = (id) => document.getElementById(id);

const esc = (s) =>
  (s || "").replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));

function showAnswer(html, isError) {
  const box = $("answer");
  box.className = "answer" + (isError ? " err" : "");
  box.innerHTML = html;
  box.classList.remove("hidden");
}

async function loadStats() {
  try {
    const response = await fetch("/api/stats");
    const data = await response.json();
    $("status").textContent =
      `${data.files} files · ${data.chunks} chunks · ${data.embedder}`;
    $("foot").textContent = `vault: ${data.vault}`;
  } catch (error) {
    $("status").textContent = "index unavailable";
  }
}

async function runSearch(question) {
  $("results").innerHTML = "";
  $("answer").classList.add("hidden");

  const response = await fetch("/api/search?q=" + encodeURIComponent(question));
  const data = await response.json();

  if (data.error) {
    $("results").innerHTML = `<article><p class="snip">${esc(data.error)}</p></article>`;
    return;
  }
  if (!data.items.length) {
    $("results").innerHTML = `<article><p class="snip">Nothing found.</p></article>`;
    return;
  }

  $("results").innerHTML = data.items
    .map(
      (hit, index) => `
    <article data-i="${index}">
      <div class="top">
        <span class="path">${esc(hit.path)}</span>
        <span class="score" title="${hit.cosine > 0 ? "vector cosine" : "matched by keywords only"}">${
        hit.cosine > 0 ? hit.cosine.toFixed(3) : "bm25"
      }</span>
      </div>
      <h2>${esc(hit.heading) || "—"}</h2>
      <p class="snip">${esc(hit.snippet)}</p>
      <div class="full hidden">${esc(hit.text)}</div>
    </article>`
    )
    .join("");

  document.querySelectorAll("article").forEach((element) => {
    element.addEventListener("click", () =>
      element.querySelector(".full").classList.toggle("hidden")
    );
  });
}

async function runAsk(question) {
  $("askBtn").disabled = true;
  showAnswer("<em>thinking…</em>", false);
  try {
    const response = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ q: question }),
    });
    const data = await response.json();

    if (data.error) {
      showAnswer(esc(data.error), true);
      return;
    }

    const sources = (data.sources || [])
      .map((source) => `[${source.n}] ${esc(source.path)} › ${esc(source.heading)}`)
      .join("<br>");
    showAnswer(`${esc(data.answer)}<div class="srcs">${sources}</div>`, false);
  } finally {
    $("askBtn").disabled = false;
  }
}

$("search").addEventListener("submit", (event) => {
  event.preventDefault();
  const question = $("q").value.trim();
  if (question) runSearch(question);
});

$("askBtn").addEventListener("click", () => {
  const question = $("q").value.trim();
  if (question) runAsk(question);
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    $("q").value = "";
    $("results").innerHTML = "";
    $("answer").classList.add("hidden");
  }
});

loadStats();
