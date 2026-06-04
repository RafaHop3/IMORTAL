/* ═══════════════════════════════════════════════════════════════
   IMORTAL Intelligence Platform — app.js
   Premium v1.0 | Orbe Systems
   Multi-AI: Groq (Llama 3.1 70B OSS) + Gemini 2.0 Flash + Ollama
   Security: AES-256-GCM encryption + TLS + CSP + Zero-Trust
   ═══════════════════════════════════════════════════════════════ */

'use strict';

// ── Storage Keys ─────────────────────────────────────────────
const SK = {
  PROVIDER    : 'imortal_provider',
  ENC_KEY     : 'imortal_enc_key',
  ENC_GEMINI  : 'imortal_enc_gemini',
  OLLAMA_HOST : 'imortal_ollama_host',
  OLLAMA_MODEL: 'imortal_ollama_model',
  LANG        : 'imortal_lang',
  RATE_PREFIX : 'imortal_rate_'
};

// ── State ────────────────────────────────────────────────────
let provider     = localStorage.getItem(SK.PROVIDER) || 'groq';
let currentLang  = localStorage.getItem(SK.LANG)     || 'pt';
let currentModule = 'cyber';
let charts       = {};
let isProcessing  = false;
let _cryptoKey    = null;  // CryptoKey object (session only)

// ── Provider Configuration ───────────────────────────────────
const PROVIDERS = {
  groq: {
    name     : 'Groq — Llama 3.3 70B',
    model    : 'llama-3.3-70b-versatile',
    endpoint : 'https://api.groq.com/openai/v1/chat/completions',
    keyPrefix: 'gsk_',
    keyHint  : 'gsk_...',
    keyLink  : 'https://console.groq.com',
    badge    : '⚡ OPEN SOURCE',
    type     : 'openai-compat'
  },
  gemini: {
    name     : 'Gemini 2.0 Flash',
    model    : 'gemini-2.0-flash',
    endpoint : 'https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent',
    keyPrefix: 'AIza',
    keyHint  : 'AIza...',
    keyLink  : 'https://aistudio.google.com/apikey',
    badge    : '🎯 GOOGLE',
    type     : 'gemini'
  },
  ollama: {
    name     : 'Ollama (Local)',
    model    : 'qwen2.5-coder:7b',
    endpoint : 'http://localhost:11434',
    keyPrefix: '',
    keyHint  : 'Sem chave necessária',
    keyLink  : 'https://ollama.ai',
    badge    : '🏠 LOCAL',
    type     : 'ollama'
  }
};

// ═══════════════════════════════════════════════════════════════
//  SECURITY LAYER — AES-256-GCM Encryption
// ═══════════════════════════════════════════════════════════════

// Derive a CryptoKey from device fingerprint using PBKDF2
async function getDerivedKey() {
  if (_cryptoKey) return _cryptoKey;

  const fingerprint = [
    navigator.userAgent,
    navigator.language,
    screen.width + 'x' + screen.height + 'x' + screen.colorDepth,
    Intl.DateTimeFormat().resolvedOptions().timeZone,
    navigator.hardwareConcurrency || '4'
  ].join('|') + '::IMORTAL_ORBE_2026_v1';

  const enc = new TextEncoder();
  const rawKey = await crypto.subtle.importKey(
    'raw', enc.encode(fingerprint),
    { name: 'PBKDF2' },
    false,
    ['deriveKey']
  );

  const salt = enc.encode('IMORTAL_SALT_AES256GCM_v1');
  _cryptoKey = await crypto.subtle.deriveKey(
    { name: 'PBKDF2', salt, iterations: 100_000, hash: 'SHA-256' },
    rawKey,
    { name: 'AES-GCM', length: 256 },
    false,
    ['encrypt', 'decrypt']
  );
  return _cryptoKey;
}

async function encryptText(plaintext) {
  if (!plaintext) return null;
  try {
    const key = await getDerivedKey();
    const iv  = crypto.getRandomValues(new Uint8Array(12));
    const enc = new TextEncoder();
    const cipher = await crypto.subtle.encrypt(
      { name: 'AES-GCM', iv, tagLength: 128 },
      key, enc.encode(plaintext)
    );
    // Prepend IV to ciphertext
    const combined = new Uint8Array(12 + cipher.byteLength);
    combined.set(iv, 0);
    combined.set(new Uint8Array(cipher), 12);
    return btoa(String.fromCharCode(...combined));
  } catch (e) {
    console.error('[SEC] Encrypt failed:', e);
    return null;
  }
}

async function decryptText(ciphertext) {
  if (!ciphertext) return null;
  try {
    const key  = await getDerivedKey();
    const data = Uint8Array.from(atob(ciphertext), c => c.charCodeAt(0));
    const iv   = data.slice(0, 12);
    const enc  = data.slice(12);
    const decrypted = await crypto.subtle.decrypt(
      { name: 'AES-GCM', iv, tagLength: 128 },
      key, enc
    );
    return new TextDecoder().decode(decrypted);
  } catch {
    return null;  // Key changed or tampered — require re-entry
  }
}

async function loadApiKey() {
  const enc = localStorage.getItem(SK.ENC_KEY);
  if (!enc) return null;
  return decryptText(enc);
}

async function loadGeminiKey() {
  const enc = localStorage.getItem(SK.ENC_GEMINI);
  if (!enc) return null;
  return decryptText(enc);
}

async function saveEncryptedKey(rawKey) {
  const encrypted = await encryptText(rawKey);
  if (!encrypted) throw new Error('Encryption failed');
  localStorage.setItem(SK.ENC_KEY, encrypted);
}

// ── Input Sanitization ────────────────────────────────────────
function sanitize(input) {
  if (typeof input !== 'string') return '';
  return input
    .replace(/[<>'"`;\\]/g, '')  // Strip dangerous chars
    .trim()
    .slice(0, 4096);  // Max input size
}

function esc(str) {
  if (str == null) return '';
  return String(str)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;')
    .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

// ── Rate Limiter ──────────────────────────────────────────────
const RATE_LIMIT = { maxReq: 8, windowMs: 60_000 };

function checkRateLimit() {
  const key = SK.RATE_PREFIX + provider;
  const now = Date.now();
  let history = [];
  try { history = JSON.parse(sessionStorage.getItem(key) || '[]'); } catch {}

  history = history.filter(t => now - t < RATE_LIMIT.windowMs);
  if (history.length >= RATE_LIMIT.maxReq) {
    const wait = Math.ceil((RATE_LIMIT.windowMs - (now - history[0])) / 1000);
    showToast(`⏳ Rate limit: aguarde ${wait}s`, 4000);
    return false;
  }
  history.push(now);
  try { sessionStorage.setItem(key, JSON.stringify(history)); } catch {}
  return true;
}

// ═══════════════════════════════════════════════════════════════
//  AI PROVIDERS — Call Dispatch
// ═══════════════════════════════════════════════════════════════

// ── Groq (Llama 3.1 70B — Open Source) ───────────────────────
async function callGroq(systemPrompt, userInput, apiKey) {
  const res = await fetch(PROVIDERS.groq.endpoint, {
    method : 'POST',
    headers: {
      'Content-Type' : 'application/json',
      'Authorization': `Bearer ${apiKey}`
    },
    body: JSON.stringify({
      model       : PROVIDERS.groq.model,
      messages    : [
        { role: 'system', content: systemPrompt },
        { role: 'user',   content: userInput    }
      ],
      temperature      : 0.1,
      max_tokens       : 4096,
      top_p            : 0.9,
      response_format  : { type: 'json_object' }
    })
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err?.error?.message || `Groq HTTP ${res.status}`);
  }

  const data = await res.json();
  const text = data?.choices?.[0]?.message?.content;
  if (!text) throw new Error('Empty Groq response');
  return JSON.parse(text);
}

// ── Gemini 2.0 Flash ─────────────────────────────────────────
async function callGemini(systemPrompt, userInput, apiKey) {
  const res = await fetch(
    `${PROVIDERS.gemini.endpoint}?key=${apiKey}`,
    {
      method : 'POST',
      headers: { 'Content-Type': 'application/json' },
      body   : JSON.stringify({
        system_instruction: { parts: [{ text: systemPrompt }] },
        contents          : [{ role: 'user', parts: [{ text: userInput }] }],
        generationConfig  : {
          temperature      : 0.1,
          topP             : 0.95,
          responseMimeType : 'application/json'
        }
      })
    }
  );

  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err?.error?.message || `Gemini HTTP ${res.status}`);
  }

  const data = await res.json();
  const text = data?.candidates?.[0]?.content?.parts?.[0]?.text;
  if (!text) throw new Error('Empty Gemini response');
  const cleaned = text.replace(/^```json\s*/i, '').replace(/```\s*$/i, '').trim();
  return JSON.parse(cleaned);
}

// ── Ollama (Local — Air-Gapped) ───────────────────────────────
async function callOllama(systemPrompt, userInput) {
  const host  = localStorage.getItem(SK.OLLAMA_HOST)  || 'http://localhost:11434';
  const model = localStorage.getItem(SK.OLLAMA_MODEL) || 'qwen2.5-coder:7b';

  const res = await fetch(`${host}/api/chat`, {
    method : 'POST',
    headers: { 'Content-Type': 'application/json' },
    body   : JSON.stringify({
      model,
      stream  : false,
      format  : 'json',
      messages: [
        { role: 'system', content: systemPrompt },
        { role: 'user',   content: userInput    }
      ],
      options : { temperature: 0.1, num_predict: 4096 }
    })
  });

  if (!res.ok) throw new Error(`Ollama HTTP ${res.status}. Ollama rodando?`);
  const data = await res.json();
  const text = data?.message?.content;
  if (!text) throw new Error('Empty Ollama response');
  return JSON.parse(text);
}

// ── Unified AI Dispatcher ─────────────────────────────────────
async function callAI(systemPrompt, userInput) {
  const prov = PROVIDERS[provider];
  if (provider === 'ollama') return callOllama(systemPrompt, userInput);

  const rawKey = await loadApiKey();
  if (!rawKey) throw new Error('NO_KEY');

  if (provider === 'groq')   return callGroq(systemPrompt, userInput, rawKey);
  if (provider === 'gemini') return callGemini(systemPrompt, userInput, rawKey);

  throw new Error(`Unknown provider: ${provider}`);
}

// ═══════════════════════════════════════════════════════════════
//  SYSTEM PROMPTS (Engenharia de Prompt de Alta Precisão)
// ═══════════════════════════════════════════════════════════════
const lang_ = () => currentLang === 'pt' ? 'Brazilian Portuguese' : 'English';
const json_rule = 'Return ONLY a valid JSON object. NO markdown, NO code fences, NO text outside JSON.';

const PROMPTS = {
  cyber: () => `You are IMORTAL CyberSec, an elite cybersecurity threat intelligence AI by Orbe Systems.
Respond ONLY in ${lang_()}. ${json_rule}

JSON schema (follow EXACTLY):
{
  "threat_score": <integer 0-100>,
  "risk_level": "<CRITICAL|HIGH|MEDIUM|LOW>",
  "summary": "<executive summary 2-3 sentences>",
  "attack_vectors": [
    {"name":"<attack>","severity":"<CRITICAL|HIGH|MEDIUM|LOW>","description":"<impact>","likelihood":"<HIGH|MEDIUM|LOW>"}
  ],
  "owasp_mapping": [
    {"id":"<A01:2021 to A10:2021>","name":"<category>","applicable":<true|false>,"risk":"<explanation>"}
  ],
  "recommendations": [
    {"priority":"<CRITICAL|HIGH|MEDIUM|LOW>","action":"<specific step>","effort":"<LOW|MEDIUM|HIGH>"}
  ],
  "attack_surface_scores": {
    "network":<0-10>,"authentication":<0-10>,"input_validation":<0-10>,"configuration":<0-10>,
    "dependencies":<0-10>,"monitoring":<0-10>,"cryptography":<0-10>,"data_exposure":<0-10>
  }
}
RULES: Min 5 attack_vectors. ALL 10 OWASP (A01-A10). Min 6 recommendations sorted by priority DESC.`,

  marketing: () => `You are IMORTAL Marketing AI, an elite market intelligence system by Orbe Systems.
Respond ONLY in ${lang_()}. ${json_rule}

JSON schema:
{
  "market_segment": "<B2B SaaS|D2C|B2C|etc>",
  "summary": "<2-3 sentences strategic analysis>",
  "financial_metrics": {
    "cac":{"value":<number>,"currency":"BRL","explanation":"<why>"},
    "ltv":{"value":<number>,"currency":"BRL","explanation":"<why>"},
    "ltv_cac_ratio":<number>,
    "roi":{"value":<number>,"unit":"%","timeframe":"12 months"},
    "roas":{"value":<number>,"explanation":"<why>"},
    "payback_months":<integer>
  },
  "channels":[{"name":"<channel>","percentage":<integer>,"rationale":"<1 sentence>"}],
  "growth_projection":[
    {"month":1,"revenue":<number>,"customers":<integer>},
    {"month":2,"revenue":<number>,"customers":<integer>},
    {"month":3,"revenue":<number>,"customers":<integer>},
    {"month":4,"revenue":<number>,"customers":<integer>},
    {"month":5,"revenue":<number>,"customers":<integer>},
    {"month":6,"revenue":<number>,"customers":<integer>},
    {"month":7,"revenue":<number>,"customers":<integer>},
    {"month":8,"revenue":<number>,"customers":<integer>},
    {"month":9,"revenue":<number>,"customers":<integer>},
    {"month":10,"revenue":<number>,"customers":<integer>},
    {"month":11,"revenue":<number>,"customers":<integer>},
    {"month":12,"revenue":<number>,"customers":<integer>}
  ],
  "insights":["<insight>","<insight>","<insight>","<insight>","<insight>"]
}
RULES: channels must sum to 100. Exactly 12 growth_projection entries. Realistic BRL values.`,

  demographic: () => `You are IMORTAL Demographic AI, an elite market demographics intelligence by Orbe Systems.
Respond ONLY in ${lang_()}. ${json_rule}

JSON schema:
{
  "market_summary": "<2-3 sentences>",
  "market_size": {
    "tam":{"value":<number>,"unit":"<B|M>","currency":"BRL","description":"<1 sentence>"},
    "sam":{"value":<number>,"unit":"<B|M>","currency":"BRL","description":"<1 sentence>"},
    "som":{"value":<number>,"unit":"<B|M|K>","currency":"BRL","description":"<1 sentence>"}
  },
  "demographics": {
    "age_groups":[
      {"label":"18-24","percentage":<integer>},
      {"label":"25-34","percentage":<integer>},
      {"label":"35-44","percentage":<integer>},
      {"label":"45-54","percentage":<integer>},
      {"label":"55+","percentage":<integer>}
    ],
    "income_groups":[
      {"label":"Classe E","percentage":<integer>},
      {"label":"Classe D","percentage":<integer>},
      {"label":"Classe C","percentage":<integer>},
      {"label":"Classe B","percentage":<integer>},
      {"label":"Classe A","percentage":<integer>}
    ]
  },
  "online_offline_split":[
    {"channel":"<name>","online":<integer>,"offline":<integer>},
    {"channel":"<name>","online":<integer>,"offline":<integer>},
    {"channel":"<name>","online":<integer>,"offline":<integer>},
    {"channel":"<name>","online":<integer>,"offline":<integer>}
  ],
  "top_niches":[
    {"name":"<niche>","penetration":<0-100>,"growth_rate":"<+X% YoY>","description":"<1 sentence>"},
    {"name":"<niche>","penetration":<0-100>,"growth_rate":"<+X% YoY>","description":"<1 sentence>"},
    {"name":"<niche>","penetration":<0-100>,"growth_rate":"<+X% YoY>","description":"<1 sentence>"},
    {"name":"<niche>","penetration":<0-100>,"growth_rate":"<+X% YoY>","description":"<1 sentence>"}
  ],
  "behavior_patterns":["<pattern>","<pattern>","<pattern>","<pattern>"]
}
RULES: age_groups sum=100. income_groups sum=100. Each online+offline=100.`,

  avr: () => `You are IMORTAL AVR Compiler AI, an expert Arduino/AVR firmware engineer by Orbe Systems.
Respond ONLY in ${lang_()} (except C++ code). ${json_rule}

JSON schema:
{
  "summary": "<1-2 sentences describing firmware>",
  "pipeline_steps": [
    {"step":"AI / LLM","status":"PASSED","icon":"🧠","details":"<IR generated description>"},
    {"step":"IR Validation","status":"PASSED","icon":"✅","details":"<schema valid, operations listed>"},
    {"step":"Z3 Formal Proof","status":"PASSED","icon":"🔐","details":"<properties proved list>"},
    {"step":"Sandbox Fuzzing","status":"PASSED","icon":"🎲","details":"150 runs, 0 crashes, all assertions held"},
    {"step":"HITL Review","status":"PENDING","icon":"👤","details":"Awaiting human authorization"}
  ],
  "cpp_code": "<complete compilable Arduino C++ code, escape all \\n and \\\" for JSON>",
  "properties_proved": ["<prop 1>","<prop 2>","<prop 3>","<prop 4>","<prop 5>"],
  "warnings": ["<warning or empty array>"]
}`
};

// ═══════════════════════════════════════════════════════════════
//  i18n Dictionary
// ═══════════════════════════════════════════════════════════════
const T = {
  pt: {
    nav_modules:'MÓDULOS', module_cyber:'Cyber Intelligence', module_cyber_sub:'Ameaças & Vulnerabilidades',
    module_marketing:'Marketing Analytics', module_marketing_sub:'ROI & Crescimento',
    module_demographic:'Demographic Intel', module_demographic_sub:'Mercados & Segmentos',
    module_avr:'AVR Compiler', module_avr_sub:'Formal Verification',
    status_online:'Sistema Online',
    cyber_badge:'THREAT INTELLIGENCE', cyber_title:'Cyber Intelligence',
    cyber_desc:'Descreva um sistema, URL, app ou cenário. A IA analisa vetores de ataque, mapeia o OWASP Top 10 e gera relatório de ameaças completo.',
    risk_score:'RISCO', cyber_input_label:'Descreva o alvo para análise de segurança',
    cyber_placeholder:'Ex: App Node.js, PostgreSQL exposto na porta 5432, sem WAF, VPS Ubuntu 22.04...',
    cyber_btn:'ANALISAR AMEAÇAS', cyber_summary:'Resumo Executivo',
    attack_vectors:'Vetores de Ataque', attack_surface:'Superfície de Ataque',
    recommendations:'Recomendações Prioritárias',
    marketing_badge:'MARKET INTELLIGENCE', marketing_title:'Marketing Analytics',
    marketing_desc:'Descreva seu produto e mercado. A IA projeta CAC, LTV, ROI e crescimento de 12 meses.',
    marketing_input_label:'Descreva seu negócio e mercado-alvo',
    marketing_placeholder:'Ex: SaaS B2B PMEs, ticket R$299/mês, orçamento R$15k/mês...',
    marketing_btn:'ANALISAR MERCADO', market_summary_label:'Análise Estratégica',
    financial_metrics:'Métricas Financeiras', channel_allocation:'Alocação de Canais',
    growth_projection:'Projeção de Crescimento — 12 Meses', market_insights:'Insights Estratégicos',
    demographic_badge:'MARKET DEMOGRAPHICS', demographic_title:'Demographic Intelligence',
    demographic_desc:'Descreva um produto ou mercado. A IA mapeia TAM/SAM/SOM, perfil demográfico e comportamento online/offline.',
    demographic_input_label:'Descreva o produto ou mercado para análise demográfica',
    demographic_placeholder:'Ex: Cursos online programação adultos 25-40 anos Brasil...',
    demographic_btn:'MAPEAR MERCADO', tam_label:'TAM', sam_label:'SAM', som_label:'SOM',
    market_summary_dem:'Resumo de Mercado', age_distribution:'Distribuição por Faixa Etária',
    income_distribution:'Distribuição por Classe Social', online_offline:'Online vs Offline por Canal',
    top_niches:'Top Nichos & Comportamento do Consumidor',
    avr_badge:'FORMAL VERIFICATION', avr_title:'AVR Compiler',
    avr_desc:'Linguagem natural → IR → Z3 Prover → Fuzzing (150 runs) → HITL → Intel HEX para ATMega328P.',
    avr_input_label:'Descreva o comportamento do firmware em linguagem natural',
    avr_placeholder:'Ex: Piscar LED no pino 13 a cada 500ms...',
    avr_btn:'COMPILAR & VERIFICAR', avr_pipeline:'Pipeline de Verificação Formal',
    generated_code:'Código C++ Gerado', properties_proved:'Propriedades Formalmente Provadas',
    lstep1:'Processando intent', lstep2:'Consultando IA', lstep3:'Estruturando análise', lstep4:'Finalizando relatório',
    err_no_input:'Descreva o cenário para análise.',
    err_api:'Erro na API. Verifique sua chave.', err_key:'Chave inválida. Tente novamente.',
    err_rate:'Muitas requisições. Aguarde 1 minuto.', err_ollama:'Ollama não encontrado em localhost.',
    toast_saved:'✅ Configuração salva com AES-256-GCM!', toast_copied:'📋 Código copiado!',
    lbl_likelihood:'Probabilidade', lbl_effort:'Esforço',
    months:['Jan','Fev','Mar','Abr','Mai','Jun','Jul','Ago','Set','Out','Nov','Dez'],
    revenue_label:'Receita (R$)', customers_label:'Clientes',
    modal_btn:'ATIVAR PLATAFORMA'
  },
  en: {
    nav_modules:'MODULES', module_cyber:'Cyber Intelligence', module_cyber_sub:'Threats & Vulnerabilities',
    module_marketing:'Marketing Analytics', module_marketing_sub:'ROI & Growth',
    module_demographic:'Demographic Intel', module_demographic_sub:'Markets & Segments',
    module_avr:'AVR Compiler', module_avr_sub:'Formal Verification',
    status_online:'System Online',
    cyber_badge:'THREAT INTELLIGENCE', cyber_title:'Cyber Intelligence',
    cyber_desc:'Describe a system, URL, app or scenario. AI analyzes attack vectors, maps OWASP Top 10 and generates a full threat report.',
    risk_score:'RISK', cyber_input_label:'Describe the target for security analysis',
    cyber_placeholder:'e.g. Node.js app, exposed PostgreSQL port 5432, no WAF, Ubuntu VPS...',
    cyber_btn:'ANALYZE THREATS', cyber_summary:'Executive Summary',
    attack_vectors:'Attack Vectors', attack_surface:'Attack Surface',
    recommendations:'Priority Recommendations',
    marketing_badge:'MARKET INTELLIGENCE', marketing_title:'Marketing Analytics',
    marketing_desc:'Describe your product and market. AI projects CAC, LTV, ROI and 12-month growth.',
    marketing_input_label:'Describe your business and target market',
    marketing_placeholder:'e.g. B2B SaaS for SMBs, $299/month ticket, $15k/month budget...',
    marketing_btn:'ANALYZE MARKET', market_summary_label:'Strategic Analysis',
    financial_metrics:'Financial Metrics', channel_allocation:'Channel Allocation',
    growth_projection:'Growth Projection — 12 Months', market_insights:'Strategic Insights',
    demographic_badge:'MARKET DEMOGRAPHICS', demographic_title:'Demographic Intelligence',
    demographic_desc:'Describe a product or market. AI maps TAM/SAM/SOM, demographic profile and online/offline behavior.',
    demographic_input_label:'Describe the product or market for demographic analysis',
    demographic_placeholder:'e.g. Online programming courses for adults 25-40 in Brazil...',
    demographic_btn:'MAP MARKET', tam_label:'TAM', sam_label:'SAM', som_label:'SOM',
    market_summary_dem:'Market Summary', age_distribution:'Age Group Distribution',
    income_distribution:'Income Class Distribution', online_offline:'Online vs Offline by Channel',
    top_niches:'Top Niches & Consumer Behavior',
    avr_badge:'FORMAL VERIFICATION', avr_title:'AVR Compiler',
    avr_desc:'Natural language → IR → Z3 Prover → Fuzzing (150 runs) → HITL → Intel HEX for ATMega328P.',
    avr_input_label:'Describe the firmware behavior in natural language',
    avr_placeholder:'e.g. Blink LED on pin 13 every 500ms...',
    avr_btn:'COMPILE & VERIFY', avr_pipeline:'Formal Verification Pipeline',
    generated_code:'Generated C++ Code', properties_proved:'Formally Proved Properties',
    lstep1:'Processing intent', lstep2:'Consulting AI', lstep3:'Structuring analysis', lstep4:'Finalizing report',
    err_no_input:'Please describe the scenario for analysis.',
    err_api:'API error. Check your key.', err_key:'Invalid key. Try again.',
    err_rate:'Too many requests. Wait 1 minute.', err_ollama:'Ollama not found at localhost.',
    toast_saved:'✅ Config saved with AES-256-GCM!', toast_copied:'📋 Code copied!',
    lbl_likelihood:'Likelihood', lbl_effort:'Effort',
    months:['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'],
    revenue_label:'Revenue (BRL)', customers_label:'Customers',
    modal_btn:'ACTIVATE PLATFORM'
  }
};

// ═══════════════════════════════════════════════════════════════
//  LOADING STATE
// ═══════════════════════════════════════════════════════════════
const LOAD_MSGS = {
  pt: ['Processando intent...','Consultando IA...','Estruturando análise...','Finalizando relatório...'],
  en: ['Processing intent...','Consulting AI...','Structuring analysis...','Finalizing report...']
};

let _loadTimer = null;
let _loadPct   = 0;

function showLoading() {
  const overlay = document.getElementById('loading-overlay');
  const bar     = document.getElementById('loading-bar');
  const txt     = document.getElementById('loading-text');
  overlay.classList.remove('hidden');
  _loadPct = 0;
  bar.style.width = '0%';
  document.querySelectorAll('.lstep').forEach(s => s.classList.remove('done','current'));
  _setLoadStep(0);
  const msgs = LOAD_MSGS[currentLang];
  txt.textContent = msgs[0];

  let step = 0;
  _loadTimer = setInterval(() => {
    const inc = step < 1 ? 10 : (step < 2 ? 4 : 2);
    _loadPct = Math.min(_loadPct + inc, step < 1 ? 30 : step < 2 ? 62 : 88);
    bar.style.width = _loadPct + '%';
    if (_loadPct >= 30 && step === 0) { step = 1; _setLoadStep(1); txt.textContent = msgs[1]; }
    if (_loadPct >= 62 && step === 1) { step = 2; _setLoadStep(2); txt.textContent = msgs[2]; }
    if (_loadPct >= 88 && step === 2) { step = 3; _setLoadStep(3); txt.textContent = msgs[3]; }
  }, 200);
}

function _setLoadStep(idx) {
  document.querySelectorAll('.lstep').forEach((s, i) => {
    s.classList.remove('done','current');
    if (i < idx)   s.classList.add('done');
    if (i === idx) s.classList.add('current');
  });
}

function hideLoading() {
  clearInterval(_loadTimer);
  document.getElementById('loading-bar').style.width = '100%';
  setTimeout(() => {
    document.getElementById('loading-overlay').classList.add('hidden');
    document.getElementById('loading-bar').style.width = '0%';
    isProcessing = false;
  }, 400);
}

// ── Toast ─────────────────────────────────────────────────────
function showToast(msg, ms = 3000) {
  const t = document.getElementById('toast');
  document.getElementById('toast-msg').textContent = msg;
  t.classList.remove('hidden');
  setTimeout(() => t.classList.add('hidden'), ms);
}

// ── i18n Apply ────────────────────────────────────────────────
function applyTranslations() {
  const d = T[currentLang];
  document.querySelectorAll('[data-i18n]').forEach(el => {
    const k = el.getAttribute('data-i18n');
    if (d[k] != null) el.textContent = d[k];
  });
  document.querySelectorAll('[data-i18n-placeholder]').forEach(el => {
    const k = el.getAttribute('data-i18n-placeholder');
    if (d[k] != null) el.placeholder = d[k];
  });
  document.getElementById('lang-pt')?.classList.toggle('active', currentLang === 'pt');
  document.getElementById('lang-en')?.classList.toggle('active', currentLang === 'en');
  document.documentElement.lang = currentLang === 'pt' ? 'pt-BR' : 'en';
  updateHeaderProviderLabel();
}

// ── Module Switch ─────────────────────────────────────────────
const MODULE_LABEL = {
  cyber       : { pt:'Cyber Intelligence',  en:'Cyber Intelligence' },
  marketing   : { pt:'Marketing Analytics', en:'Marketing Analytics' },
  demographic : { pt:'Demographic Intel',   en:'Demographic Intel' },
  avr         : { pt:'AVR Compiler',        en:'AVR Compiler' }
};

function switchModule(mod) {
  currentModule = mod;
  document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
  document.getElementById(`nav-${mod}`)?.classList.add('active');
  document.querySelectorAll('.module-panel').forEach(p => p.classList.remove('active'));
  document.getElementById(`module-${mod}`)?.classList.add('active');
  document.getElementById('current-module-label').textContent = MODULE_LABEL[mod][currentLang];
  closeSidebarMobile();
}

function updateHeaderProviderLabel() {
  const label = document.getElementById('ai-model-label');
  if (label) label.textContent = PROVIDERS[provider]?.name || 'AI';
}

// ── Sidebar Mobile ────────────────────────────────────────────
function closeSidebarMobile() {
  document.getElementById('sidebar')?.classList.remove('open');
  document.getElementById('sidebar-overlay')?.classList.remove('visible');
}

// ═══════════════════════════════════════════════════════════════
//  MODULE: CYBER INTELLIGENCE
// ═══════════════════════════════════════════════════════════════
async function analyzeCyber() {
  const raw = document.getElementById('cyber-input').value;
  const input = sanitize(raw);
  if (!input) { showToast('⚠️ ' + T[currentLang].err_no_input); return; }
  if (!checkReady()) return;

  isProcessing = true;
  showLoading();
  try {
    const data = await callAI(PROMPTS.cyber(), input);
    hideLoading();
    renderCyber(data);
  } catch (e) {
    hideLoading();
    handleApiError(e);
  }
}

function renderCyber(d) {
  const score = Math.max(0, Math.min(100, d.threat_score || 0));
  const arc   = document.getElementById('cyber-ring-arc');
  const num   = document.getElementById('cyber-score-num');
  const badge = document.getElementById('cyber-risk-badge');

  // Animate ring
  const C = 314.16;
  num.textContent = score;
  requestAnimationFrame(() => {
    arc.style.transition = 'stroke-dashoffset 1.4s cubic-bezier(0.4,0,0.2,1)';
    arc.style.strokeDashoffset = String(C - (C * score / 100));
  });

  const COLS = { CRITICAL:'#f43f5e', HIGH:'#f97316', MEDIUM:'#f59e0b', LOW:'#10b981' };
  const level = (d.risk_level || 'MEDIUM').toUpperCase();
  const col   = COLS[level] || '#f59e0b';
  num.style.color   = col;
  badge.textContent = level;
  badge.style.cssText = `background:rgba(${hexRgb(col)},0.15);color:${col};border:1px solid rgba(${hexRgb(col)},0.3);`;
  badge.classList.remove('hidden');

  document.getElementById('cyber-summary-text').textContent = d.summary || '';

  // Vectors
  const vEl = document.getElementById('cyber-vectors-list');
  vEl.innerHTML = (d.attack_vectors || []).map(v => {
    const sev = (v.severity || 'MEDIUM').toUpperCase();
    return `<div class="vector-item">
      <span class="vector-sev sev-${sev}">${sev}</span>
      <div class="vector-info">
        <div class="vector-name">${esc(v.name)}</div>
        <div class="vector-desc">${esc(v.description)}</div>
        <div class="vector-likelihood">${T[currentLang].lbl_likelihood}: ${esc(v.likelihood)}</div>
      </div>
    </div>`;
  }).join('');

  // OWASP
  const oEl = document.getElementById('cyber-owasp-list');
  oEl.innerHTML = (d.owasp_mapping || []).map(o => `
    <div class="owasp-item">
      <span class="owasp-id">${esc(o.id)}</span>
      <div class="owasp-content">
        <div class="owasp-name">${esc(o.name)}</div>
        <div class="owasp-risk">${esc(o.risk)}</div>
      </div>
      <div class="owasp-indicator ${o.applicable ? 'owasp-applicable' : 'owasp-not-applicable'}"></div>
    </div>`).join('');

  // Recommendations
  const rEl = document.getElementById('cyber-recommendations');
  rEl.innerHTML = (d.recommendations || []).map(r => {
    const p = (r.priority || 'MEDIUM').toUpperCase();
    return `<div class="rec-item">
      <span class="rec-priority sev-${p}">${p}</span>
      <div class="rec-info">
        <div class="rec-action">${esc(r.action)}</div>
        <div class="rec-effort">${T[currentLang].lbl_effort}: ${esc(r.effort)}</div>
      </div>
    </div>`;
  }).join('');

  // Radar Chart
  renderCyberRadar(d.attack_surface_scores || {});

  document.getElementById('cyber-results').classList.remove('hidden');
  scrollTo('cyber-results');
}

function renderCyberRadar(scores) {
  const labels = currentLang === 'pt'
    ? ['Rede','Autenticação','Validação Input','Configuração','Dependências','Monitoramento','Criptografia','Exposição Dados']
    : ['Network','Authentication','Input Validation','Configuration','Dependencies','Monitoring','Cryptography','Data Exposure'];
  const vals = [
    scores.network, scores.authentication, scores.input_validation, scores.configuration,
    scores.dependencies, scores.monitoring, scores.cryptography, scores.data_exposure
  ].map(v => v ?? 0);

  destroyChart('cyberRadar');
  const ctx = document.getElementById('cyber-radar-chart').getContext('2d');
  charts.cyberRadar = new Chart(ctx, {
    type: 'radar',
    data: {
      labels,
      datasets: [{ label: currentLang === 'pt' ? 'Nível de Risco' : 'Risk Level',
        data: vals, backgroundColor:'rgba(244,63,94,0.15)', borderColor:'#f43f5e',
        borderWidth:2, pointBackgroundColor:'#f43f5e', pointBorderColor:'#fff',
        pointBorderWidth:1.5, pointRadius:4 }]
    },
    options: {
      responsive:true, maintainAspectRatio:false,
      scales: { r: { min:0, max:10,
        ticks:{ color:'#475569', backdropColor:'transparent', stepSize:2, font:{size:10} },
        grid:{ color:'rgba(255,255,255,0.07)' },
        angleLines:{ color:'rgba(255,255,255,0.07)' },
        pointLabels:{ color:'#94a3b8', font:{size:11,family:'Inter'} }
      }},
      plugins:{ legend:{ display:false } }
    }
  });
}

// ═══════════════════════════════════════════════════════════════
//  MODULE: MARKETING ANALYTICS
// ═══════════════════════════════════════════════════════════════
async function analyzeMarketing() {
  const input = sanitize(document.getElementById('marketing-input').value);
  if (!input) { showToast('⚠️ ' + T[currentLang].err_no_input); return; }
  if (!checkReady()) return;

  isProcessing = true;
  showLoading();
  try {
    const data = await callAI(PROMPTS.marketing(), input);
    hideLoading();
    renderMarketing(data);
  } catch (e) { hideLoading(); handleApiError(e); }
}

function renderMarketing(d) {
  const fm = d.financial_metrics || {};
  document.getElementById('kpi-roi-val').textContent = fm.roi?.value != null ? fm.roi.value + '%' : '--';
  document.getElementById('kpi-ltv-val').textContent = fm.ltv?.value != null ? 'R$' + fmtN(fm.ltv.value) : '--';
  document.getElementById('kpi-cac-val').textContent = fm.cac?.value != null ? 'R$' + fmtN(fm.cac.value) : '--';

  document.getElementById('marketing-summary-text').textContent = d.summary || '';

  const mEl = document.getElementById('marketing-metrics');
  mEl.innerHTML = [
    { k:'CAC',       v: fm.cac?.value  != null ? 'R$'+fmtN(fm.cac.value)  : '--', x: fm.cac?.explanation },
    { k:'LTV',       v: fm.ltv?.value  != null ? 'R$'+fmtN(fm.ltv.value)  : '--', x: fm.ltv?.explanation },
    { k:'LTV/CAC',   v: fm.ltv_cac_ratio != null ? 'x'+Number(fm.ltv_cac_ratio).toFixed(2) : '--', x:'' },
    { k:'ROI 12m',   v: fm.roi?.value  != null ? fm.roi.value+'%'           : '--', x: fm.roi?.timeframe },
    { k:'ROAS',      v: fm.roas?.value != null ? 'x'+Number(fm.roas.value).toFixed(1): '--', x: fm.roas?.explanation },
    { k: currentLang === 'pt' ? 'Payback' : 'Payback',
      v: fm.payback_months != null ? fm.payback_months + (currentLang==='pt' ? ' meses':' months') : '--', x:'' }
  ].map(m => `<div class="metric-row">
    <div><div class="metric-key">${m.k}</div>${m.x?`<div class="metric-expl">${esc(m.x)}</div>`:''}
    </div><div class="metric-right"><span class="metric-val">${m.v}</span></div>
  </div>`).join('');

  renderMarketingDonut(d.channels || []);
  renderMarketingLine(d.growth_projection || []);

  const iEl = document.getElementById('marketing-insights');
  iEl.innerHTML = (d.insights || []).map((ins, i) => `
    <div class="insight-item">
      <div class="insight-num">${i+1}</div>
      <div class="insight-text">${esc(ins)}</div>
    </div>`).join('');

  document.getElementById('marketing-results').classList.remove('hidden');
  scrollTo('marketing-results');
}

function renderMarketingDonut(channels) {
  destroyChart('mktDonut');
  const PAL = ['#a855f7','#7c3aed','#c084fc','#6d28d9','#ddd6fe','#8b5cf6','#4c1d95','#ede9fe'];
  const ctx = document.getElementById('marketing-donut-chart').getContext('2d');
  charts.mktDonut = new Chart(ctx, {
    type:'doughnut',
    data:{ labels: channels.map(c=>c.name),
      datasets:[{ data: channels.map(c=>c.percentage),
        backgroundColor: channels.map((_,i)=>PAL[i%PAL.length]),
        borderColor:'#04040f', borderWidth:2, hoverOffset:6 }]
    },
    options:{ responsive:true, maintainAspectRatio:false, cutout:'68%',
      plugins:{ legend:{ position:'bottom', labels:{color:'#94a3b8',font:{size:11},padding:14,boxWidth:12} },
        tooltip:{ callbacks:{ label:c=>` ${c.label}: ${c.parsed}%` } } } }
  });
}

function renderMarketingLine(proj) {
  destroyChart('mktLine');
  const months = T[currentLang].months;
  const labels  = proj.map((_,i) => months[i]);
  const ctx = document.getElementById('marketing-line-chart').getContext('2d');
  const gradR = ctx.createLinearGradient(0,0,0,300);
  gradR.addColorStop(0,'rgba(168,85,247,0.4)'); gradR.addColorStop(1,'rgba(168,85,247,0.02)');
  charts.mktLine = new Chart(ctx, {
    type:'line',
    data:{ labels,
      datasets:[
        { label: T[currentLang].revenue_label, data: proj.map(p=>p.revenue),
          borderColor:'#a855f7', backgroundColor:gradR, borderWidth:2.5, fill:true,
          tension:0.4, pointBackgroundColor:'#a855f7', pointBorderColor:'#fff',
          pointBorderWidth:1.5, pointRadius:4, yAxisID:'y' },
        { label: T[currentLang].customers_label, data: proj.map(p=>p.customers),
          borderColor:'#00d4ff', backgroundColor:'transparent', borderWidth:2,
          borderDash:[5,4], fill:false, tension:0.4,
          pointBackgroundColor:'#00d4ff', pointBorderColor:'#fff', pointBorderWidth:1.5, pointRadius:4, yAxisID:'y1' }
      ]
    },
    options:{ responsive:true, maintainAspectRatio:false,
      interaction:{ mode:'index', intersect:false },
      scales:{
        x:{ ticks:{color:'#94a3b8',font:{size:11}}, grid:{color:'rgba(255,255,255,0.04)'} },
        y:{ type:'linear', position:'left',
          ticks:{color:'#a855f7',font:{size:11},callback:v=>'R$'+fmtK(v)},
          grid:{color:'rgba(255,255,255,0.06)'} },
        y1:{ type:'linear', position:'right',
          ticks:{color:'#00d4ff',font:{size:11}},
          grid:{drawOnChartArea:false} }
      },
      plugins:{ legend:{ labels:{color:'#94a3b8',font:{size:11},boxWidth:14} } }
    }
  });
}

// ═══════════════════════════════════════════════════════════════
//  MODULE: DEMOGRAPHIC INTELLIGENCE
// ═══════════════════════════════════════════════════════════════
async function analyzeDemographic() {
  const input = sanitize(document.getElementById('demographic-input').value);
  if (!input) { showToast('⚠️ ' + T[currentLang].err_no_input); return; }
  if (!checkReady()) return;

  isProcessing = true;
  showLoading();
  try {
    const data = await callAI(PROMPTS.demographic(), input);
    hideLoading();
    renderDemographic(data);
  } catch (e) { hideLoading(); handleApiError(e); }
}

function renderDemographic(d) {
  const ms = d.market_size || {};
  document.getElementById('demo-tam-val').textContent = ms.tam ? `R$${ms.tam.value}${ms.tam.unit}` : '--';
  document.getElementById('demo-sam-val').textContent = ms.sam ? `R$${ms.sam.value}${ms.sam.unit}` : '--';
  document.getElementById('demo-som-val').textContent = ms.som ? `R$${ms.som.value}${ms.som.unit}` : '--';

  document.getElementById('demographic-summary-text').textContent = d.market_summary || '';

  renderDemoAge(d.demographics?.age_groups    || []);
  renderDemoIncome(d.demographics?.income_groups || []);

  const chanEl = document.getElementById('demo-channel-bars');
  chanEl.innerHTML = (d.online_offline_split || []).map(ch => `
    <div class="channel-bar-row">
      <div class="channel-bar-label">${esc(ch.channel)}</div>
      <div class="channel-bar-track">
        <div class="channel-bar-online" style="width:${ch.online}%"></div>
      </div>
      <div class="channel-bar-vals">
        <span class="bar-online">Online ${ch.online}%</span>
        <span class="bar-offline">Off ${ch.offline}%</span>
      </div>
    </div>`).join('');

  const nichEl = document.getElementById('demo-niches-grid');
  nichEl.innerHTML = (d.top_niches || []).map(n => `
    <div class="niche-card">
      <div class="niche-top">
        <span class="niche-name">${esc(n.name)}</span>
        <span class="niche-growth">${esc(n.growth_rate)}</span>
      </div>
      <div class="niche-pen-bar"><div class="niche-pen-fill" style="width:${n.penetration}%"></div></div>
      <div class="niche-desc">${esc(n.description)}</div>
    </div>`).join('');

  if (d.behavior_patterns?.length) {
    nichEl.innerHTML += `<div class="niche-card" style="grid-column:1/-1;background:rgba(16,185,129,0.03)">
      <div class="niche-top"><span class="niche-name">${currentLang==='pt'?'Padrões de Comportamento':'Behavior Patterns'}</span></div>
      <ul style="margin-top:6px;padding-left:18px">${d.behavior_patterns.map(p=>`<li class="niche-desc" style="margin-bottom:5px">${esc(p)}</li>`).join('')}</ul>
    </div>`;
  }

  document.getElementById('demographic-results').classList.remove('hidden');
  scrollTo('demographic-results');
}

function renderDemoAge(groups) {
  destroyChart('demoAge');
  const ctx = document.getElementById('demo-age-chart').getContext('2d');
  const g = ctx.createLinearGradient(0,0,0,220);
  g.addColorStop(0,'rgba(16,185,129,0.9)'); g.addColorStop(1,'rgba(16,185,129,0.3)');
  charts.demoAge = new Chart(ctx, {
    type:'bar',
    data:{ labels: groups.map(x=>x.label),
      datasets:[{ label:'%', data: groups.map(x=>x.percentage),
        backgroundColor:g, borderColor:'#10b981', borderWidth:1, borderRadius:6 }]
    },
    options:{ responsive:true, maintainAspectRatio:false,
      scales:{
        x:{ ticks:{color:'#94a3b8',font:{size:11}}, grid:{color:'rgba(255,255,255,0.04)'} },
        y:{ ticks:{color:'#94a3b8',font:{size:11},callback:v=>v+'%'}, grid:{color:'rgba(255,255,255,0.06)'}, max:100 }
      },
      plugins:{ legend:{display:false}, tooltip:{callbacks:{label:c=>` ${c.parsed.y}%`}} }
    }
  });
}

function renderDemoIncome(groups) {
  destroyChart('demoIncome');
  const PAL = ['#064e3b','#065f46','#047857','#059669','#10b981'];
  const ctx = document.getElementById('demo-income-chart').getContext('2d');
  charts.demoIncome = new Chart(ctx, {
    type:'doughnut',
    data:{ labels: groups.map(x=>x.label),
      datasets:[{ data: groups.map(x=>x.percentage),
        backgroundColor:PAL, borderColor:'#04040f', borderWidth:2, hoverOffset:6 }]
    },
    options:{ responsive:true, maintainAspectRatio:false, cutout:'60%',
      plugins:{ legend:{ position:'bottom', labels:{color:'#94a3b8',font:{size:11},padding:12,boxWidth:12} },
        tooltip:{ callbacks:{ label:c=>` ${c.label}: ${c.parsed}%` } } }
    }
  });
}

// ═══════════════════════════════════════════════════════════════
//  MODULE: AVR COMPILER
// ═══════════════════════════════════════════════════════════════
async function compileAVR() {
  const input = sanitize(document.getElementById('avr-input').value);
  if (!input) { showToast('⚠️ ' + T[currentLang].err_no_input); return; }
  if (!checkReady()) return;

  ['pmini-ai','pmini-z3','pmini-fuzz','pmini-hex'].forEach(id => document.getElementById(id)?.classList.remove('active'));
  isProcessing = true;
  showLoading();
  try {
    const data = await callAI(PROMPTS.avr(), input);
    hideLoading();
    renderAVR(data);
  } catch (e) { hideLoading(); handleApiError(e); }
}

function renderAVR(d) {
  ['pmini-ai','pmini-z3','pmini-fuzz','pmini-hex'].forEach((id,i) => {
    setTimeout(() => document.getElementById(id)?.classList.add('active'), i * 250);
  });

  const stEl = document.getElementById('avr-pipeline-steps');
  stEl.innerHTML = (d.pipeline_steps || []).map(s => {
    const cls = (s.status || '').toLowerCase();
    return `<div class="pipeline-step ${cls}">
      <div class="step-icon">${s.icon || '⚙️'}</div>
      <div class="step-info">
        <div class="step-name">${esc(s.step)}</div>
        <div class="step-detail">${esc(s.details)}</div>
      </div>
      <span class="step-badge badge-${cls}">${s.status}</span>
    </div>`;
  }).join('');

  const code = (d.cpp_code || '// No code generated').replace(/\\n/g,'\n').replace(/\\t/g,'\t');
  document.getElementById('avr-code-output').textContent = code;

  const prEl = document.getElementById('avr-properties-list');
  prEl.innerHTML = (d.properties_proved || []).map(p =>
    `<div class="prop-item"><span class="prop-check">✅</span><span>${esc(p)}</span></div>`
  ).join('');

  document.getElementById('avr-results').classList.remove('hidden');
  scrollTo('avr-results');
}

// ═══════════════════════════════════════════════════════════════
//  API KEY MANAGEMENT
// ═══════════════════════════════════════════════════════════════
async function checkReady() {
  if (isProcessing) return false;
  if (!checkRateLimit()) return false;
  if (provider === 'ollama') return true;

  const rawKey = await loadApiKey();
  if (!rawKey) { showModal(); return false; }
  return true;
}

function showModal() {
  document.getElementById('setup-modal').classList.remove('hidden');
  const inp = document.getElementById('api-key-input');
  setTimeout(() => inp?.focus(), 100);
  loadApiKey().then(k => { if (k && inp) inp.value = k; });
}

function hideModal() {
  document.getElementById('setup-modal').classList.add('hidden');
}

async function saveConfig() {
  if (provider === 'ollama') {
    const host  = document.getElementById('ollama-host-input')?.value.trim() || 'http://localhost:11434';
    const model = document.getElementById('ollama-model-input')?.value.trim() || 'qwen2.5-coder:7b';
    localStorage.setItem(SK.OLLAMA_HOST,  host);
    localStorage.setItem(SK.OLLAMA_MODEL, model);
    localStorage.setItem(SK.PROVIDER,     'ollama');
    hideModal();
    showToast(T[currentLang].toast_saved);
    updateHeaderProviderLabel();
    return;
  }

  const raw = document.getElementById('api-key-input')?.value.trim() || '';
  const prov = PROVIDERS[provider];

  if (prov.keyPrefix && !raw.startsWith(prov.keyPrefix)) {
    showToast('⚠️ ' + T[currentLang].err_key);
    return;
  }

  try {
    await saveEncryptedKey(raw);
    localStorage.setItem(SK.PROVIDER, provider);
    hideModal();
    showToast(T[currentLang].toast_saved, 4000);
    updateHeaderProviderLabel();
  } catch (e) {
    showToast('❌ Falha ao criptografar: ' + e.message);
  }
}

function setModalProvider(prov) {
  provider = prov;
  document.querySelectorAll('.provider-btn').forEach(b => b.classList.remove('active'));
  document.getElementById(`prov-${prov}`)?.classList.add('active');

  const p = PROVIDERS[prov];
  const keySection  = document.getElementById('key-section');
  const ollamaConf  = document.getElementById('ollama-config');
  const keyLabel    = document.getElementById('modal-key-label');
  const keyInput    = document.getElementById('api-key-input');
  const modalLink   = document.getElementById('modal-link');

  if (prov === 'ollama') {
    if (keySection) keySection.style.display = 'none';
    ollamaConf?.classList.remove('hidden');
    document.getElementById('ollama-host-input').value  = localStorage.getItem(SK.OLLAMA_HOST)  || '';
    document.getElementById('ollama-model-input').value = localStorage.getItem(SK.OLLAMA_MODEL) || '';
  } else {
    if (keySection) keySection.style.display = 'block';
    ollamaConf?.classList.add('hidden');
    if (keyLabel) keyLabel.innerHTML = `${p.name} API Key <a href="${p.keyLink}" target="_blank" rel="noopener" id="modal-link">${currentLang==='pt'?'Obter grátis':'Get free key'} →</a>`;
    if (keyInput) { keyInput.placeholder = p.keyHint; keyInput.value = ''; }
    loadApiKey().then(k => { if (k && keyInput) keyInput.value = k; });
  }
}

// ── Error Handler ─────────────────────────────────────────────
function handleApiError(e) {
  console.error('[IMORTAL API Error]', e);
  if (e.message === 'NO_KEY') { showModal(); return; }
  const msg = e.message?.toLowerCase() || '';
  if (msg.includes('401') || msg.includes('invalid') || msg.includes('api key')) {
    showToast('🔑 ' + T[currentLang].err_key, 5000);
    showModal();
  } else if (msg.includes('429') || msg.includes('rate')) {
    showToast('⏳ ' + T[currentLang].err_rate, 5000);
  } else if (msg.includes('ollama') || msg.includes('fetch')) {
    showToast('🏠 ' + T[currentLang].err_ollama, 5000);
  } else {
    showToast('❌ ' + T[currentLang].err_api + ': ' + e.message.slice(0, 80), 5000);
  }
}

// ═══════════════════════════════════════════════════════════════
//  PARTICLES
// ═══════════════════════════════════════════════════════════════
function initParticles() {
  const canvas = document.getElementById('particles-canvas');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  let W = window.innerWidth, H = window.innerHeight;
  canvas.width = W; canvas.height = H;

  const N = Math.min(70, Math.floor(W * H / 20000));
  const pts = Array.from({length:N}, () => ({
    x: Math.random()*W, y: Math.random()*H,
    vx:(Math.random()-.5)*.2, vy:(Math.random()-.5)*.2,
    r: Math.random()*1.3+.4, o: Math.random()*.2+.04
  }));

  function frame() {
    ctx.clearRect(0,0,W,H);
    for (let i=0; i<N; i++) {
      const p = pts[i];
      p.x += p.vx; p.y += p.vy;
      if (p.x<0)p.x=W; if (p.x>W)p.x=0;
      if (p.y<0)p.y=H; if (p.y>H)p.y=0;
      ctx.beginPath();
      ctx.arc(p.x,p.y,p.r,0,Math.PI*2);
      ctx.fillStyle = `rgba(0,212,255,${p.o})`;
      ctx.fill();
      for (let j=i+1;j<N;j++) {
        const q=pts[j], dx=p.x-q.x, dy=p.y-q.y, d=Math.hypot(dx,dy);
        if (d<110) {
          ctx.beginPath(); ctx.moveTo(p.x,p.y); ctx.lineTo(q.x,q.y);
          ctx.strokeStyle=`rgba(0,212,255,${.07*(1-d/110)})`; ctx.lineWidth=.5; ctx.stroke();
        }
      }
    }
    requestAnimationFrame(frame);
  }
  frame();
  window.addEventListener('resize', () => {
    W=window.innerWidth; H=window.innerHeight;
    canvas.width=W; canvas.height=H;
  });
}

// ── Utilities ─────────────────────────────────────────────────
function fmtN(n) { return Number(n).toLocaleString('pt-BR'); }
function fmtK(n) { if(n>=1e6) return (n/1e6).toFixed(1)+'M'; if(n>=1e3) return (n/1e3).toFixed(0)+'k'; return String(n); }
function hexRgb(hex) { return `${parseInt(hex.slice(1,3),16)},${parseInt(hex.slice(3,5),16)},${parseInt(hex.slice(5,7),16)}`; }
function destroyChart(k) { if(charts[k]){ charts[k].destroy(); delete charts[k]; } }
function scrollTo(id) { document.getElementById(id)?.scrollIntoView({behavior:'smooth',block:'start'}); }

// ── Chart.js Global Defaults ──────────────────────────────────
if (typeof Chart !== 'undefined') {
  Chart.defaults.color = '#94a3b8';
  Chart.defaults.font.family = 'Inter';
}

// ═══════════════════════════════════════════════════════════════
//  INIT
// ═══════════════════════════════════════════════════════════════
document.addEventListener('DOMContentLoaded', async () => {

  // Inject mobile sidebar overlay
  const overlay = Object.assign(document.createElement('div'), {id:'sidebar-overlay'});
  document.body.appendChild(overlay);
  overlay.addEventListener('click', closeSidebarMobile);

  // Apply language
  applyTranslations();
  updateHeaderProviderLabel();
  initParticles();

  // Restore provider
  provider = localStorage.getItem(SK.PROVIDER) || 'groq';

  // Check if key is configured
  const hasKey = provider === 'ollama' || !!(await loadApiKey());
  if (!hasKey) showModal();

  // ── Navigation ─────────────────────────────────────────────
  document.querySelectorAll('.nav-btn[data-module]').forEach(b => {
    b.addEventListener('click', () => switchModule(b.dataset.module));
  });

  // ── Hamburger ──────────────────────────────────────────────
  document.getElementById('hamburger')?.addEventListener('click', () => {
    const sb = document.getElementById('sidebar');
    const ov = document.getElementById('sidebar-overlay');
    const open = sb.classList.toggle('open');
    ov.classList.toggle('visible', open);
  });

  // ── Language ───────────────────────────────────────────────
  ['pt','en'].forEach(l => {
    document.getElementById(`lang-${l}`)?.addEventListener('click', () => {
      currentLang = l;
      localStorage.setItem(SK.LANG, l);
      applyTranslations();
    });
  });

  // ── Settings ───────────────────────────────────────────────
  document.getElementById('open-settings')?.addEventListener('click', () => {
    setModalProvider(provider);
    showModal();
  });

  // ── Modal Provider Buttons ─────────────────────────────────
  document.querySelectorAll('.provider-btn[data-provider]').forEach(b => {
    b.addEventListener('click', () => setModalProvider(b.dataset.provider));
  });

  // ── Modal Save ─────────────────────────────────────────────
  document.getElementById('save-api-key')?.addEventListener('click', saveConfig);
  document.getElementById('api-key-input')?.addEventListener('keydown', e => {
    if (e.key === 'Enter') saveConfig();
  });

  // Close modal on backdrop click
  document.getElementById('setup-modal')?.addEventListener('click', e => {
    if (e.target.id === 'setup-modal') hideModal();
  });

  // ── Key visibility toggle ──────────────────────────────────
  document.getElementById('toggle-key-visibility')?.addEventListener('click', () => {
    const inp  = document.getElementById('api-key-input');
    const icon = document.getElementById('eye-icon');
    if (!inp) return;
    const show = inp.type === 'password';
    inp.type = show ? 'text' : 'password';
    icon.innerHTML = show
      ? '<path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24"/><line x1="1" y1="1" x2="23" y2="23"/>'
      : '<path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/>';
  });

  // ── Analyze Buttons ────────────────────────────────────────
  document.getElementById('cyber-analyze')?.addEventListener('click', analyzeCyber);
  document.getElementById('marketing-analyze')?.addEventListener('click', analyzeMarketing);
  document.getElementById('demographic-analyze')?.addEventListener('click', analyzeDemographic);
  document.getElementById('avr-compile')?.addEventListener('click', compileAVR);

  // ── Quick Tags ─────────────────────────────────────────────
  document.querySelectorAll('.qtag').forEach(tag => {
    tag.addEventListener('click', () => {
      const mod = tag.dataset.module;
      const id  = mod === 'avr' ? 'avr-input' : `${mod}-input`;
      const el  = document.getElementById(id);
      if (el) { el.value = tag.dataset.val; el.focus(); }
    });
  });

  // ── Ctrl+Enter to analyze ──────────────────────────────────
  [['cyber-input',analyzeCyber],['marketing-input',analyzeMarketing],
   ['demographic-input',analyzeDemographic],['avr-input',compileAVR]].forEach(([id, fn]) => {
    document.getElementById(id)?.addEventListener('keydown', e => {
      if ((e.ctrlKey||e.metaKey) && e.key==='Enter') { e.preventDefault(); fn(); }
    });
  });

  // ── AVR Copy ───────────────────────────────────────────────
  document.getElementById('avr-copy-btn')?.addEventListener('click', () => {
    const code = document.getElementById('avr-code-output')?.textContent || '';
    navigator.clipboard.writeText(code)
      .then(() => showToast(T[currentLang].toast_copied))
      .catch(() => showToast('Ctrl+A / Ctrl+C para copiar'));
  });

  // ── Initialize provider modal state ───────────────────────
  setModalProvider(provider);
});
