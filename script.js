const queryInput = document.getElementById('queryInput');
const searchBtn = document.getElementById('searchBtn');
const statusEl = document.getElementById('status');
const podiumEl = document.getElementById('podium');
const podiumTitle = document.getElementById('podiumTitle');
const boardSection = document.getElementById('boardSection');
const boardEl = document.getElementById('board');
const interpretationEl = document.getElementById('interpretation');

document.querySelectorAll('.chip').forEach(chip => {
  chip.addEventListener('click', () => {
    queryInput.value = chip.dataset.q;
    runSearch();
  });
});

searchBtn.addEventListener('click', runSearch);
queryInput.addEventListener('keydown', (e) => {
  if (e.key === 'Enter') runSearch();
});

function setStatus(msg, isError){
  statusEl.textContent = msg;
  statusEl.classList.remove('hidden');
  statusEl.classList.toggle('error', !!isError);
}
function clearStatus(){
  statusEl.classList.add('hidden');
  statusEl.textContent = '';
}

function faviconLogo(domain){
  return `https://logo.clearbit.com/${domain}`;
}

function logoBadgeHTML(domain, name, size){
  const initial = (name || domain || '?').trim().charAt(0).toUpperCase();
  const cls = size === 'small' ? 'b-logo' : 'logo-badge';
  const fallbackSize = size === 'small' ? '13px' : '22px';
  return `
    <div class="${cls}">
      <img src="${faviconLogo(domain)}" alt=""
           onerror="this.style.display='none'; this.nextElementSibling.style.display='flex';">
      <span class="fallback" style="display:none; font-size:${fallbackSize};">${initial}</span>
    </div>`;
}

const DEFAULT_DATA = {
  interpretation: "A solid, well-rounded everyday pick — sample field, search above for your own.",
  products: [
    { name: "AirPods Pro 2", brand: "Apple", price: "$249", url: "https://www.apple.com/airpods-pro/", domain: "apple.com", tagline: "Best all-round noise cancelling earbuds", score: 96 },
    { name: "WH-1000XM5", brand: "Sony", price: "$399", url: "https://www.sony.com/", domain: "sony.com", tagline: "Class-leading over-ear noise cancelling", score: 93 },
    { name: "QuietComfort Ultra", brand: "Bose", price: "$429", url: "https://www.bose.com/", domain: "bose.com", tagline: "Plushest comfort for long flights", score: 90 },
    { name: "Galaxy Buds3 Pro", brand: "Samsung", price: "$249", url: "https://www.samsung.com/", domain: "samsung.com", tagline: "Great pick if you're on Android", score: 87 },
    { name: "Nothing Ear", brand: "Nothing", price: "$149", url: "https://nothing.tech/", domain: "nothing.tech", tagline: "Standout design, surprisingly good sound", score: 84 },
    { name: "Soundcore Space One", brand: "Anker", price: "$99", url: "https://www.soundcore.com/", domain: "soundcore.com", tagline: "Best budget noise cancelling headphones", score: 81 },
    { name: "Beats Fit Pro", brand: "Beats", price: "$199", url: "https://www.beats.com/", domain: "beats.com", tagline: "Secure fit, great for workouts", score: 79 },
    { name: "LinkBuds S", brand: "Sony", price: "$179", url: "https://www.sony.com/", domain: "sony.com", tagline: "Tiny, light, easy all-day wear", score: 76 }
  ]
};

async function runSearch(){
  const query = queryInput.value.trim();
  if (!query){
    setStatus('Type roughly what you want first! 👀', true);
    return;
  }

  searchBtn.disabled = true;
  searchBtn.textContent = 'Judging…';
  setStatus('Searching the field and scoring contenders…');

  try{
    const data = await fetchRankings(query);
    renderResults(data);
    clearStatus();
  }catch(err){
    console.error(err);
    setStatus("Couldn't reach the judges — check your connection and try again.", true);
  }finally{
    searchBtn.disabled = false;
    searchBtn.textContent = 'Find winners';
  }
}

async function fetchRankings(query){
  const systemPrompt = `You are a product research judge. Given a vague, informal product request, use web search to find real, currently available products that fit well.

Return ONLY raw JSON. No markdown fences, no commentary before or after. Match exactly this shape:

{"interpretation":"one short sentence restating what you think they're shopping for","products":[{"name":"...","brand":"...","price":"$XX or a short range","url":"https://real-page-you-found","domain":"bare-domain.com","tagline":"under 9 words on why it ranks here","score":0-100}]}

Rules:
- Include exactly 8 products, sorted by score descending (best first).
- Use real products and real URLs found via search (a retailer or brand product page), not invented ones.
- "domain" must be the bare root domain of "url" (e.g. "apple.com"), used only for a logo lookup.
- Keep every tagline under 9 words.
- Output nothing but the JSON object.`;

  const response = await fetch("https://api.anthropic.com/v1/messages", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      model: "claude-sonnet-4-6",
      max_tokens: 1000,
      system: systemPrompt,
      messages: [
        { role: "user", content: `Vague request: "${query}"` }
      ],
      tools: [
        { type: "web_search_20250305", name: "web_search" }
      ]
    })
  });

  if (!response.ok){
    throw new Error('API request failed: ' + response.status);
  }

  const json = await response.json();
  const text = (json.content || [])
    .filter(block => block.type === 'text')
    .map(block => block.text)
    .join('\n')
    .trim();

  const cleaned = text.replace(/^```json/i, '').replace(/^```/, '').replace(/```$/, '').trim();
  const firstBrace = cleaned.indexOf('{');
  const lastBrace = cleaned.lastIndexOf('}');
  if (firstBrace === -1 || lastBrace === -1){
    throw new Error('No JSON found in response');
  }
  const parsed = JSON.parse(cleaned.slice(firstBrace, lastBrace + 1));
  if (!parsed.products || parsed.products.length < 3){
    throw new Error('Not enough products returned');
  }
  return parsed;
}

function renderResults(data){
  const products = data.products;
  const top3 = products.slice(0, 3);
  const rest = products.slice(3);

  if (data.interpretation){
    interpretationEl.innerHTML = `Reading this as: <strong>${escapeHTML(data.interpretation)}</strong>`;
  }

  podiumEl.innerHTML = top3.map((p, i) => podiumCardHTML(p, i + 1)).join('');

  if (rest.length){
    boardEl.innerHTML = boardHeadHTML() + rest.map((p, i) => boardRowHTML(p, i + 4)).join('');
  }
}

renderResults(DEFAULT_DATA);

function podiumCardHTML(p, rank){
  const crown = rank === 1 ? '👑' : rank === 2 ? '🥈' : '🥉';
  const score = Math.max(0, Math.min(100, Math.round(p.score || 0)));
  return `
    <div class="pod-card rank-${rank}">
      <a class="pod-tile" href="${escapeAttr(p.url)}" target="_blank" rel="noopener">
        <span class="crown">${crown}</span>
        ${logoBadgeHTML(p.domain, p.name, 'large')}
        <div class="pod-name">${escapeHTML(p.name)}</div>
        <div class="pod-brand">${escapeHTML(p.brand || '')}</div>
        <div class="pod-tagline">${escapeHTML(p.tagline || '')}</div>
        <div class="pod-price">${escapeHTML(p.price || '')}</div>
        <div class="score-bar-wrap"><div class="score-bar-fill" style="width:${score}%;"></div></div>
        <div class="pod-score-label">SCORE ${score}</div>
      </a>
      <div class="rank-plate">${rank}</div>
    </div>`;
}

function boardHeadHTML(){
  return `
    <div class="board-row head">
      <div>#</div><div></div><div>Product</div><div>Price</div><div>Why</div><div style="justify-self:end;">Score</div>
    </div>`;
}

function boardRowHTML(p, rank){
  const score = Math.max(0, Math.min(100, Math.round(p.score || 0)));
  return `
    <a class="board-row" href="${escapeAttr(p.url)}" target="_blank" rel="noopener">
      <div class="b-rank">${rank}</div>
      ${logoBadgeHTML(p.domain, p.name, 'small')}
      <div><div class="b-name">${escapeHTML(p.name)}</div><div class="b-brand">${escapeHTML(p.brand || '')}</div></div>
      <div class="b-price">${escapeHTML(p.price || '')}</div>
      <div class="b-tagline">${escapeHTML(p.tagline || '')}</div>
      <div class="b-score-pill">${score}</div>
    </a>`;
}

function escapeHTML(str){
  const div = document.createElement('div');
  div.textContent = str == null ? '' : String(str);
  return div.innerHTML;
}
function escapeAttr(str){
  return (str || '#').replace(/"/g, '&quot;');
}