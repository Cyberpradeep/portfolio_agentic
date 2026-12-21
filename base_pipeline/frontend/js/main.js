import { AvatarController } from './avatar.js?v=105';
import { soundFX } from './soundFx.js';

// ==========================================================================
// DOM ELEMENTS
// ==========================================================================
const convHistoryEl = document.getElementById('convHistory');
const convActiveEl = document.getElementById('convActive');
const activeStatementEl = convActiveEl ? convActiveEl.querySelector('.active-statement') : null;
const userQueryBadgeEl = document.getElementById('userQueryBadge');
const userQueryTextEl = document.getElementById('userQueryText');
const genuiContainerEl = document.getElementById('genuiContainer');
const textInputEl = document.getElementById('textInput');
const sendBtn = document.getElementById('sendBtn');
const talkBtn = document.getElementById('talkBtn');
const talkBtnTextEl = document.getElementById('talkBtnText');
const stopVoiceBtn = document.getElementById('stopVoiceBtn');
const voiceStatusLabelEl = document.getElementById('voiceStatusLabel');
const voiceStatusDotEl = document.getElementById('voiceStatusDot');
const editorialColumnEl = document.getElementById('editorialColumn');
const mobileTranscriptToggleBtn = document.getElementById('mobileTranscriptToggle');
const mobileNavMenuEl = document.getElementById('mobileNavMenu');
const mobileMenuBtn = document.getElementById('mobileMenuBtn');
const mobileFitBtn = document.getElementById('mobileFitBtn');
const mobileContactBtn = document.getElementById('mobileContactBtn');
const unifiedDockEl = document.getElementById('unifiedDock');
const switchToTextBtn = document.getElementById('switchToTextBtn');
const idleSwitchToTextBtn = document.getElementById('idleSwitchToTextBtn');
const idleTalkBtn = document.getElementById('idleTalkBtn');
const contactModalBtn = document.getElementById('contactModalBtn');
const fitAnalyzerNavBtn = document.getElementById('fitAnalyzerNavBtn');
const traceToggleBtn = document.getElementById('traceToggleBtn');
const traceDrawerEl = document.getElementById('traceDrawer');
const traceBodyEl = document.getElementById('traceBody');
// ==========================================================================
// STATE
// ==========================================================================
const mediaHandler = new MediaHandler();
let isVoiceActive = false;
let currentStreamingChunk = '';
let preferredIdleMode = 'text';



// Global AudioContext unlocker on first user interaction
const unlockAudioOnGesture = () => {
  mediaHandler.initializeAudio();
  soundFX.init();
  document.removeEventListener('click', unlockAudioOnGesture);
  document.removeEventListener('keydown', unlockAudioOnGesture);
  document.removeEventListener('touchstart', unlockAudioOnGesture);
};
document.addEventListener('click', unlockAudioOnGesture, { once: true });
document.addEventListener('keydown', unlockAudioOnGesture, { once: true });
document.addEventListener('touchstart', unlockAudioOnGesture, { once: true });

// ==========================================================================
// GEMINI WEBSOCKET CLIENT
// ==========================================================================
let hasEverEngaged = false;

function handleSessionPaused() {
  console.log('[SESSION] Standby triggered. Context preserved.');
  isVoiceActive = false;
  AvatarController.setVoiceActive(false);
  mediaHandler.stopAudio();
  mediaHandler.stopAudioPlayback();
  AvatarController.setAvatarState('idle');
  AvatarController.setSpeaking(false);
  updateVoiceButtonUI(true);
  setDockMode('voice');
  if (activeStatementEl && !activeStatementEl.textContent.includes('Voice paused')) {
    pushToHistory(activeStatementEl.textContent);
    activeStatementEl.textContent = 'Voice paused. Tap play to resume or switch to typing.';
    activeStatementEl.classList.remove('is-medium-text', 'is-long-text');
  }
}

function setVoiceStatus(label, isLive = true) {
  if (voiceStatusLabelEl) {
    voiceStatusLabelEl.textContent = label;
  }
  if (voiceStatusDotEl) {
    voiceStatusDotEl.classList.toggle('is-paused', !isLive);
  }
}

function revealMobileTranscriptToggle() {
  if (mobileTranscriptToggleBtn) {
    mobileTranscriptToggleBtn.classList.remove('is-hidden');
  }
}

function syncSendBtnState() {
  if (!sendBtn || !textInputEl) return;
  const hasText = textInputEl.value.trim().length > 0;
  sendBtn.disabled = false;
  sendBtn.dataset.mode = hasText ? 'send' : 'voice';
  sendBtn.classList.toggle('is-ready', hasText);
  sendBtn.classList.remove('is-disabled');
  const label = hasText ? 'Send query' : 'Start voice conversation';
  sendBtn.title = label;
  sendBtn.setAttribute('aria-label', label);
}

async function startVoiceSession() {
  soundFX.playRelayClick();
  mediaHandler.initializeAudio();
  isVoiceActive = true;
  AvatarController.setVoiceActive(true);
  updateVoiceButtonUI(false);
  setDockMode('voice');
  setVoiceStatus('Connecting…', true);
  if (!geminiClient.isConnected()) {
    geminiClient.connect();
  }
  AvatarController.setAvatarState('listening');
  try {
    await mediaHandler.startAudio((pcm16Data) => {
      if (geminiClient.isConnected()) {
        geminiClient.sendAudio(pcm16Data);
      }
    });
  } catch (err) {
    handleMicStartFailure(err);
  }
}

function setMobileTranscriptExpanded(expanded) {
  if (!editorialColumnEl || !mobileTranscriptToggleBtn) return;
  editorialColumnEl.classList.toggle('is-mobile-expanded', expanded);
  mobileTranscriptToggleBtn.setAttribute('aria-expanded', expanded ? 'true' : 'false');
  const labelEl = mobileTranscriptToggleBtn.querySelector('.mtt-label');
  if (labelEl) {
    labelEl.textContent = expanded ? 'Hide' : 'Show reply';
  } else {
    mobileTranscriptToggleBtn.textContent = expanded ? 'Hide' : 'Show reply';
  }
}

function endVoiceSession() {
  isVoiceActive = false;
  hasEverEngaged = false;
  voiceTurnClearedGenUI = false;
  AvatarController.setVoiceActive(false);
  mediaHandler.stopAudio();
  mediaHandler.stopAudioPlayback();
  geminiClient.disconnect({ paused: false });
  AvatarController.setAvatarState('idle');
  AvatarController.setSpeaking(false);
  updateVoiceButtonUI(false);
  const nextIdle = preferredIdleMode === 'voice' ? 'voice-idle' : 'text';
  setDockMode(nextIdle);
  clearGenUI();
  if (activeStatementEl) {
    activeStatementEl.textContent = nextIdle === 'voice-idle'
      ? 'Voice session ended. Tap Talk to start again or switch to typing.'
      : 'Voice session ended. Type below or tap the waveform to start again.';
    activeStatementEl.classList.remove('is-medium-text', 'is-long-text');
  }
}

function pauseVoiceForTextMode() {
  preferredIdleMode = 'text';
  if (isVoiceActive || (geminiClient && geminiClient.isConnectingOrConnected())) {
    isVoiceActive = false;
    AvatarController.setVoiceActive(false);
    mediaHandler.stopAudio();
    mediaHandler.stopAudioPlayback();
    geminiClient.disconnect({ paused: true });
    AvatarController.setAvatarState('idle');
    AvatarController.setSpeaking(false);
    updateVoiceButtonUI(true);
  }
  setDockMode('text');
}

function handleMicStartFailure(err, { isAutoGreet = false } = {}) {
  console.warn('[MIC] Microphone unavailable or denied:', err);
  mediaHandler.stopAudio();
  mediaHandler.stopAudioPlayback();
  isVoiceActive = false;
  preferredIdleMode = 'text';
  if (isAutoGreet) {
    hasEverEngaged = false;
  }
  AvatarController.setVoiceActive(false);
  updateVoiceButtonUI();
  setDockMode('text');
  AvatarController.setAvatarState('idle');
  AvatarController.setSpeaking(false);

  if (geminiClient && geminiClient.isConnectingOrConnected()) {
    geminiClient.disconnect();
  }

  if (isAutoGreet) {
    notifyGreetingStarted();
  }

  resetInactivityWatchdog();

  if (activeStatementEl) {
    activeStatementEl.textContent = 'Microphone access was denied or is unavailable. Switched to text mode — type your question below!';
    activeStatementEl.classList.remove('is-medium-text', 'is-long-text');
  }
}

function setDockMode(mode, { focusInput = false } = {}) {
  if (!unifiedDockEl) return;
  unifiedDockEl.classList.remove('is-voice-mode', 'is-text-mode', 'is-voice-idle');
  if (mode === 'text') {
    unifiedDockEl.classList.add('is-text-mode');
    if (focusInput && textInputEl) {
      setTimeout(() => textInputEl.focus(), 120);
    }
  } else if (mode === 'voice-idle') {
    unifiedDockEl.classList.add('is-voice-idle');
  } else {
    unifiedDockEl.classList.add('is-voice-mode');
  }
}

let hasRevealedIntro = false;
function notifyGreetingStarted() {
  if (hasRevealedIntro) return;
  hasRevealedIntro = true;
  console.log('[AUTOGREET] Inbound voice/speech stream active: dispatching session:ready_to_reveal...');
  window.dispatchEvent(new CustomEvent('session:ready_to_reveal'));
}

const geminiClient = new GeminiClient({
  autoConnect: false,
  onOpen: () => {
    console.log('[WS] Connected to /audio');
    if (isVoiceActive) {
      AvatarController.setAvatarState('listening');
    } else {
      AvatarController.setAvatarState('idle');
    }
    const introStatusEl = document.getElementById('introStatusText');
    if (introStatusEl) {
      introStatusEl.textContent = 'VOICE LINK CONNECTED...';
    }
  },
  onInterruption: () => {
    mediaHandler.stopAudioPlayback();
    currentStreamingChunk = '';
    AvatarController.setSpeaking(false);
    AvatarController.setAvatarState(isVoiceActive ? 'listening' : 'idle');
  },
  onSessionIdChange: () => {
    rebindEventSource();
  },
  onMessage: (event) => {
    if (typeof event.data === 'string') {
      try {
        const payload = JSON.parse(event.data);
        handleServerPayload(payload);
      } catch (_) {}
      return;
    }

    // Binary: 24kHz PCM audio frames from Gemini Live speech output
    mediaHandler.playAudio(event.data);
    notifyGreetingStarted();
    AvatarController.setAvatarState('speaking');
    AvatarController.setSpeaking(true);
  },
  onSessionPaused: (payload) => {
    handleSessionPaused();
  },
  onClose: (event, meta) => {
    console.log('[WS] Disconnected from /audio', meta);
    if (meta && meta.wasPaused) {
      if (meta.wasExplicit) {
        isVoiceActive = false;
        AvatarController.setVoiceActive(false);
        AvatarController.setAvatarState('idle');
        AvatarController.setSpeaking(false);
        updateVoiceButtonUI(true);
      } else {
        handleSessionPaused();
      }
    } else {
      AvatarController.setAvatarState('idle');
      AvatarController.setSpeaking(false);
      isVoiceActive = false;
      AvatarController.setVoiceActive(false);
      updateVoiceButtonUI(Boolean(meta && meta.wasExplicit && hasEverEngaged));
    }
  },
  onError: (e) => {
    console.error('[WS] Error:', e);
    notifyGreetingStarted();
  }
});

// ==========================================================================
// SSE /events — TOOL/GENUI BROADCAST CHANNEL
// ==========================================================================
let eventSource = null;
function rebindEventSource() {
  if (eventSource) {
    eventSource.close();
    eventSource = null;
  }
  setupEventSource();
}

function setupEventSource() {
  if (eventSource) return;
  try {
    const sid = (geminiClient && geminiClient.sessionId) || sessionStorage.getItem('portfolio_session_id') || '';
    const sseUrl = sid ? `/events?session_id=${encodeURIComponent(sid)}` : '/events';
    eventSource = new EventSource(sseUrl);
    eventSource.onmessage = (e) => {
      try {
        const payload = JSON.parse(e.data);
        handleServerPayload(payload);
      } catch (_) {}
    };
    eventSource.onerror = () => {
      if (eventSource) {
        eventSource.close();
        eventSource = null;
        setTimeout(setupEventSource, 3000);
      }
    };
  } catch (_) {}
}

// ==========================================================================
// INIT
// ==========================================================================
function init() {
  AvatarController.initAvatar('viewer');
  setupEventListeners();
  setupEventSource();
}

// ==========================================================================
// CONVERSATIONAL STACK (Left Editorial Column)
// ==========================================================================
function pushToHistory(text) {
  if (!text || !convHistoryEl) return;
  const clean = text.trim();
  if (
    !clean ||
    clean === 'Thinking...' ||
    clean.startsWith('Synthesizing') ||
    clean.startsWith('Initializing') ||
    clean.startsWith('Neural Link') ||
    clean.startsWith('Connecting') ||
    clean.startsWith('Error:') ||
    clean.startsWith('Microphone access') ||
    clean.startsWith('Voice dialogue is paused') ||
    clean.startsWith('Unable to reach') ||
    clean === '...'
  ) {
    return;
  }

  const item = document.createElement('div');
  item.className = 'conv-history-item';
  item.textContent = clean;
  item.title = 'Click to paste into prompt';
  item.setAttribute('role', 'button');
  item.tabIndex = 0;

  const activateHistoryItem = () => {
    pauseVoiceForTextMode();
    if (textInputEl) {
      textInputEl.value = clean;
      syncSendBtnState();
      setTimeout(() => textInputEl.focus(), 140);
    }
  };

  item.addEventListener('click', activateHistoryItem);
  item.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      activateHistoryItem();
    }
  });
  convHistoryEl.appendChild(item);

  // Keep max 2 blurred history items
  while (convHistoryEl.children.length > 2) {
    convHistoryEl.removeChild(convHistoryEl.firstChild);
  }
}

function setUserQueryBadge(text) {
  if (!userQueryBadgeEl || !userQueryTextEl) return;
  const clean = (text || '').trim();
  if (clean) {
    userQueryTextEl.textContent = clean;
    userQueryBadgeEl.classList.remove('is-hidden');
  } else {
    userQueryBadgeEl.classList.add('is-hidden');
  }
}

function dismissPromptSparks() {}

function handleNewUserTurn(userQuery, preserveGenUI = false) {
  // Dismiss idle reasoning stream upon dialogue engagement
  dismissIdleStream();

  // Permanently dismiss prompt sparks on user dialogue
  dismissPromptSparks();

  // Stop existing audio playback immediately
  mediaHandler.stopAudioPlayback();

  // Dismiss previous GenUI cards unless explicitly preserved
  if (!preserveGenUI) {
    clearGenUI();
  }

  if (activeStatementEl && activeStatementEl.textContent) {
    pushToHistory(activeStatementEl.textContent);
  }
  revealMobileTranscriptToggle();
  setUserQueryBadge(userQuery);
  currentStreamingChunk = '';
  if (activeStatementEl) {
    activeStatementEl.textContent = 'Synthesizing response...';
    activeStatementEl.classList.remove('is-medium-text', 'is-long-text');
  }
  if (convActiveEl) {
    convActiveEl.scrollTop = 0;
  }
  AvatarController.setAvatarState('thinking');
  AvatarController.updateTranscript(`YOU: ${userQuery}`);
}

function sanitizeSafeUrl(rawUrl) {
  if (!rawUrl) return null;
  const trimmed = String(rawUrl).trim();
  if (trimmed.startsWith('/static/')) {
    return trimmed;
  }
  try {
    const parsed = new URL(trimmed, window.location.origin);
    if (parsed.protocol === 'https:' || parsed.protocol === 'http:') {
      return parsed.href;
    }
  } catch (_) {}
  return null;
}

function renderSafeMarkdown(targetEl, rawText) {
  if (!targetEl) return;
  const frag = document.createDocumentFragment();
  const tokenRegex = /(\*\*[^*]+\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\))/g;
  let lastIdx = 0;
  let match;

  while ((match = tokenRegex.exec(rawText)) !== null) {
    if (match.index > lastIdx) {
      frag.appendChild(document.createTextNode(rawText.slice(lastIdx, match.index)));
    }
    const token = match[0];
    if (token.startsWith('**') && token.endsWith('**')) {
      const strong = document.createElement('strong');
      strong.textContent = token.slice(2, -2);
      frag.appendChild(strong);
    } else if (token.startsWith('`') && token.endsWith('`')) {
      const code = document.createElement('code');
      code.textContent = token.slice(1, -1);
      frag.appendChild(code);
    } else if (token.startsWith('[')) {
      const linkMatch = /^\[([^\]]+)\]\(([^)]+)\)$/.exec(token);
      if (linkMatch) {
        const safeHref = sanitizeSafeUrl(linkMatch[2]);
        if (safeHref) {
          const a = document.createElement('a');
          a.href = safeHref;
          a.textContent = linkMatch[1];
          a.target = '_blank';
          a.rel = 'noopener noreferrer';
          frag.appendChild(a);
        } else {
          frag.appendChild(document.createTextNode(linkMatch[1]));
        }
      } else {
        frag.appendChild(document.createTextNode(token));
      }
    }
    lastIdx = tokenRegex.lastIndex;
  }

  if (lastIdx < rawText.length) {
    frag.appendChild(document.createTextNode(rawText.slice(lastIdx)));
  }

  targetEl.replaceChildren(frag);
}

function handleAssistantStreamChunk(aiText, isFinal = false) {
  if (!activeStatementEl) return;

  currentStreamingChunk = (aiText || '').trim();

  if (currentStreamingChunk) {
    notifyGreetingStarted();
    revealMobileTranscriptToggle();
    renderSafeMarkdown(activeStatementEl, currentStreamingChunk);

    // Dynamic Font Scaling based on text volume
    const charCount = currentStreamingChunk.length;
    if (charCount > 220) {
      activeStatementEl.classList.add('is-long-text');
      activeStatementEl.classList.remove('is-medium-text');
    } else if (charCount > 95) {
      activeStatementEl.classList.add('is-medium-text');
      activeStatementEl.classList.remove('is-long-text');
    } else {
      activeStatementEl.classList.remove('is-medium-text', 'is-long-text');
    }

    // Smart auto-scroll: only follow stream if user was already near the bottom (prevents scroll-fighting if user is reading previous text)
    if (convActiveEl && convActiveEl.scrollHeight > convActiveEl.clientHeight) {
      const distanceFromBottom = convActiveEl.scrollHeight - convActiveEl.scrollTop - convActiveEl.clientHeight;
      if (distanceFromBottom < 48) {
        convActiveEl.scrollTop = convActiveEl.scrollHeight;
      }
    }

    // Option A on mobile: keep transcript tucked unless message contains clickable link or error
    if (window.matchMedia('(max-width: 640px)').matches) {
      const hasLinkOrError = Boolean(
        activeStatementEl.querySelector('a') ||
        /^(error:|unable to reach|i encountered an issue)/i.test(currentStreamingChunk)
      );
      if (hasLinkOrError) {
        setMobileTranscriptExpanded(true);
      }
    }

    AvatarController.updateTranscript(currentStreamingChunk);
  }
}

// Global server payload deduplication (prevents concurrent WebSocket + SSE duplicates)
const processedEventIds = new Set();
const recentEventFingerprints = new Map();

function isDuplicateServerPayload(payload) {
  if (!payload || !payload.type) return false;

  // 1. Backend-assigned unique event ID
  if (payload.id) {
    if (processedEventIds.has(payload.id)) {
      return true;
    }
    processedEventIds.add(payload.id);
    if (processedEventIds.size > 200) {
      const first = processedEventIds.values().next().value;
      processedEventIds.delete(first);
    }
    return false;
  }

  // 2. Fallback payload fingerprint (2.5s window to filter dual WS + SSE delivery)
  const fp = `${payload.type}:${payload.state || ''}:${payload.url || (payload.project && payload.project.name) || payload.text || ''}`;
  const now = Date.now();
  const last = recentEventFingerprints.get(fp);
  if (last && (now - last) < 2500) {
    return true;
  }
  recentEventFingerprints.set(fp, now);
  if (recentEventFingerprints.size > 60) {
    for (const [k, t] of recentEventFingerprints.entries()) {
      if (now - t > 8000) recentEventFingerprints.delete(k);
    }
  }
  return false;
}

let lastOpenedLinkUrl = '';
let lastOpenedLinkTimestamp = 0;

function openSingleExternalWindow(rawUrl) {
  const url = sanitizeSafeUrl(rawUrl);
  if (!url) {
    console.warn('[OPEN_LINK] Blocked unsafe or invalid URL:', rawUrl);
    return;
  }
  const now = Date.now();

  // Deduplicate identical URLs within 4 seconds
  if (url === lastOpenedLinkUrl && (now - lastOpenedLinkTimestamp) < 4000) {
    console.log('[OPEN_LINK] Ignored duplicate request for URL:', url);
    return;
  }

  // Throttle rapid successive window openings (minimum 1.5s gap)
  if ((now - lastOpenedLinkTimestamp) < 1500) {
    console.log('[OPEN_LINK] Throttled rapid consecutive window opening:', url);
    return;
  }

  lastOpenedLinkUrl = url;
  lastOpenedLinkTimestamp = now;

  console.log('[OPEN_LINK] Opening exactly 1 window for:', url);

  // Single clean trigger: create an anchor element, click once, and clean up.
  // Never run both window.open AND a.click() sequentially.
  try {
    const a = document.createElement('a');
    a.href = url;
    a.target = '_blank';
    a.rel = 'noopener noreferrer';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
  } catch (err) {
    console.warn('[OPEN_LINK] Anchor click failed, attempting window.open:', err);
    try {
      window.open(url, '_blank', 'noopener,noreferrer');
    } catch (_) {}
  }
}

// ==========================================================================
// SERVER PAYLOAD HANDLER
// ==========================================================================
let voiceTurnClearedGenUI = false;
let lastToolGenUITimestamp = 0;

function dismissStaleGenUIForNewVoiceTurn() {
  // Ignore events emitted immediately after a tool opened a brand-new card for this turn
  if (!voiceTurnClearedGenUI && isGenUIState && (Date.now() - lastToolGenUITimestamp) > 800) {
    clearGenUI();
    voiceTurnClearedGenUI = true;
  }
}

function handleServerPayload(payload) {
  if (!payload || !payload.type) return;

  // Filter out duplicate events dispatched across both WebSocket and SSE channels
  if (isDuplicateServerPayload(payload)) {
    return;
  }

  switch (payload.type) {
    case 'voice_turn_start': {
      dismissStaleGenUIForNewVoiceTurn();
      break;
    }

    case 'user_stream': {
      const liveUserText = (payload.text || '').trim();
      if (liveUserText) {
        dismissStaleGenUIForNewVoiceTurn();
        setUserQueryBadge(liveUserText);
        AvatarController.updateTranscript(`YOU: ${liveUserText}`);
      }
      break;
    }

    case 'assistant_stream': {
      const liveAiText = (payload.text || '').trim();
      if (liveAiText) {
        handleAssistantStreamChunk(liveAiText, false);
      }
      break;
    }

    case 'user': {
      const userText = (payload.text || '').trim();
      if (userText) {
        const justOpenedNewCard = (Date.now() - lastToolGenUITimestamp) <= 1500;
        handleNewUserTurn(userText, justOpenedNewCard);
      }
      break;
    }

    case 'assistant': {
      const aiText = (payload.text || '').trim();
      if (aiText) {
        handleAssistantStreamChunk(aiText, true);
      }
      break;
    }

    case 'turn_complete':
      currentStreamingChunk = '';
      voiceTurnClearedGenUI = false;
      if (isVoiceActive) {
        AvatarController.setAvatarState('listening');
      } else {
        AvatarController.setAvatarState('idle');
      }
      AvatarController.setSpeaking(false);
      resetInactivityWatchdog();
      break;

    case 'status': {
      const state = payload.state || 'idle';
      if (state === 'listening') {
        dismissStaleGenUIForNewVoiceTurn();
        AvatarController.setAvatarState('listening');
        if (isVoiceActive) setVoiceStatus('Listening…', true);
      } else if (state === 'thinking') {
        AvatarController.setAvatarState('thinking');
        if (isVoiceActive) setVoiceStatus('Thinking…', true);
      } else if (state === 'speaking') {
        AvatarController.setAvatarState('speaking');
        if (isVoiceActive) setVoiceStatus('Speaking…', true);
      } else if (state === 'connected' || state === 'idle' || state === 'ready') {
        if (isVoiceActive) {
          AvatarController.setAvatarState('listening');
          setVoiceStatus('Listening…', true);
        } else {
          AvatarController.setAvatarState('idle');
        }
      }
      break;
    }

    case 'interruption':
      mediaHandler.stopAudioPlayback();
      currentStreamingChunk = '';
      dismissStaleGenUIForNewVoiceTurn();
      voiceTurnClearedGenUI = false;
      AvatarController.setSpeaking(false);
      AvatarController.setAvatarState(isVoiceActive ? 'listening' : 'idle');
      break;

    case 'session_paused':
      handleSessionPaused();
      break;

    // --- GenUI Tool Events ---
    case 'show_project':
      if (payload.project) {
        renderGenUIProjectBento(payload.project);
      }
      break;

    case 'show_projects':
      if (payload.projects) {
        renderGenUIProjectsList(payload.projects);
      }
      break;

    case 'show_skills':
      if (payload.quadrants) {
        renderGenUISkillsMatrix(payload.quadrants);
      }
      break;

    case 'show_experience':
      AvatarController.unlockScreen();
      if (payload.experience) {
        renderGenUIExperienceTimeline(payload.experience);
      }
      break;

    case 'show_certifications':
      if (payload.certifications) {
        const isSingle = !!payload.single_cert;
        renderGenUICertifications(payload.certifications, isSingle);

        if (isSingle) {
          const list = Array.isArray(payload.certifications) ? payload.certifications : [payload.certifications];
          const cert = list[0] || {};
          const imgUrl = payload.active_image || cert.image || '/static/assests/azure_ai_apps_and_agents_associate.png';
          const title = payload.title || cert.name || 'AZURE AI AGENTS ASSOCIATE';
          AvatarController.displayImage(imgUrl, title, true);
        } else if (payload.images && payload.images.length > 0) {
          AvatarController.displayImageCarousel(payload.images, 3.8);
        } else {
          const list = Array.isArray(payload.certifications) ? payload.certifications : (payload.certifications.completed_certifications || []);
          const certImages = list.filter(c => c.image).map(c => ({ url: c.image, title: c.name }));
          if (certImages.length > 1) {
            AvatarController.displayImageCarousel(certImages, 3.8);
          } else if (certImages.length === 1) {
            AvatarController.displayImage(certImages[0].url, certImages[0].title, true);
          } else {
            AvatarController.displayImage('/static/assests/azure_ai_apps_and_agents_associate.png', 'AZURE AI AGENTS ASSOCIATE', true);
          }
        }
      }
      break;

    case 'show_github_activity':
      AvatarController.unlockScreen();
      renderGenUIGitHubActivity(payload);
      break;

    case 'open_link':
      if (payload.url) {
        openSingleExternalWindow(payload.url);
      }
      break;

    case 'trace_update':
      if (payload.trace) {
        updateTraceInspector(payload.trace);
      }
      break;

    case 'error': {
      const errMsg = payload.message || payload.error || 'An unexpected error occurred.';
      console.error('[SERVER_ERROR]', errMsg);
      if (activeStatementEl) {
        activeStatementEl.textContent = `Error: ${errMsg}`;
      }
      AvatarController.setAvatarState('idle');
      AvatarController.setSpeaking(false);
      break;
    }
  }
}// ==========================================================================
// STUDIO RIGHT FLANK GENUI RENDERERS
// ==========================================================================

let lastGenUICall = null;

let isGenUIState = false;
let genUIExitTimer = null;

function setGenUIOpen(isOpen) {
  if (isOpen && genUIExitTimer) {
    clearTimeout(genUIExitTimer);
    genUIExitTimer = null;
  }
  const changed = isGenUIState !== isOpen;
  isGenUIState = isOpen;
  if (isOpen) {
    lastToolGenUITimestamp = Date.now();
    document.body.classList.add('has-genui-open');
    dismissIdleStream();
  } else {
    document.body.classList.remove('has-genui-open');
    resetInactivityWatchdog();
  }
  AvatarController.setGenUIActive(isOpen);
  if (changed) {
    soundFX.playShutter();
  }
}

function clearGenUI(options) {
  const immediate = Boolean(options && options.immediate === true);
  if (genUIExitTimer) {
    clearTimeout(genUIExitTimer);
    genUIExitTimer = null;
  }
  lastGenUICall = null;
  setGenUIOpen(false);
  AvatarController.clearImage();

  if (!genuiContainerEl) return;
  const activeSlate = genuiContainerEl.querySelector('.studio-slate');
  if (immediate || !activeSlate) {
    genuiContainerEl.innerHTML = '';
    return;
  }

  // Smooth exit animation before removing DOM node (respects prefers-reduced-motion)
  activeSlate.classList.add('is-exiting');
  const exitMs = window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 230;
  genUIExitTimer = setTimeout(() => {
    if (genuiContainerEl && !isGenUIState) {
      genuiContainerEl.innerHTML = '';
    }
    genUIExitTimer = null;
  }, exitMs);
}

// Helper: Escape HTML strings safely
function escapeHtml(str) {
  if (!str) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

// --------------------------------------------------------------------------
// 1. PROJECTS OVERVIEW (Multi-Project Slate)
// --------------------------------------------------------------------------
function renderGenUIProjectsList(projects) {
  if (!projects || !Array.isArray(projects)) return;
  clearGenUI({ immediate: true });
  lastGenUICall = { type: 'projects', payload: projects };
  setGenUIOpen(true);

  const slate = document.createElement('div');
  slate.className = 'studio-slate slate-stagger';

  const rowsHtml = projects.slice(0, 5).map((p, idx) => {
    let techs = p.techs || [];
    if (!Array.isArray(techs)) techs = [];
    const chipsHtml = techs.slice(0, 3).map(t => `<span class="slate-chip">${escapeHtml(t)}</span>`).join('');

    return `
      <div class="slate-project-item" data-project-idx="${idx}">
        <div class="slate-project-header">
          <span class="slate-project-num">0${idx + 1} //</span>
          <h4 class="slate-project-title">${escapeHtml(p.name)}</h4>
          <span class="slate-project-arrow">↗</span>
        </div>
        <p class="slate-project-summary">${escapeHtml(p.summary || '')}</p>
        <div class="slate-project-chips">${chipsHtml}</div>
      </div>
    `;
  }).join('<div class="slate-divider"></div>');

  slate.innerHTML = `
    <div class="slate-header">
      <span class="slate-tag">SPECIMEN // FEATURED SYSTEMS (0${Math.min(projects.length, 5)})</span>
      <button class="slate-close-btn" type="button" aria-label="Close">ESC ×</button>
    </div>
    
    <h3 class="slate-title">Engineered Pipelines</h3>
    <p class="slate-lead">Select any specimen below to inspect its architecture, latency, and capabilities.</p>
    
    <div class="slate-projects-list">${rowsHtml}</div>
  `;

  slate.querySelector('.slate-close-btn').addEventListener('click', clearGenUI);

  slate.querySelectorAll('.slate-project-item').forEach((item) => {
    item.addEventListener('click', () => {
      const idx = parseInt(item.dataset.projectIdx, 10);
      const proj = projects[idx];
      if (proj) {
        renderGenUIProjectBento(proj);
        sendUserQuery(`Tell me about your ${proj.name} project in detail`, true);
      }
    });
  });

  genuiContainerEl.appendChild(slate);
}

// --------------------------------------------------------------------------
// 2. SINGLE PROJECT SPECIMEN BENTO (Deep Dive)
// --------------------------------------------------------------------------
function renderGenUIProjectBento(project) {
  if (!project) return;
  clearGenUI({ immediate: true });
  lastGenUICall = { type: 'project', payload: project };
  setGenUIOpen(true);

  const slate = document.createElement('div');
  slate.className = 'studio-slate slate-stagger';

  let modelsList = '';
  let frameworksList = '';
  if (project.technologies) {
    if (typeof project.technologies === 'object' && !Array.isArray(project.technologies)) {
      if (project.technologies.models) modelsList = project.technologies.models.join(' · ');
      if (project.technologies.frameworks) frameworksList = project.technologies.frameworks.join(' · ');
    } else if (Array.isArray(project.technologies)) {
      frameworksList = project.technologies.slice(0, 4).join(' · ');
    }
  }

  const features = project.features || project.architecture_concepts || [];
  const featuresListHtml = features.slice(0, 4).map(f => `<li>${escapeHtml(f)}</li>`).join('');

  let actionsHtml = '';
  if (project.github_url) {
    actionsHtml += `<a href="${escapeHtml(project.github_url)}" target="_blank" rel="noopener noreferrer" class="slate-btn primary">GitHub ↗</a>`;
  }
  if (project.live_link) {
    actionsHtml += `<a href="${escapeHtml(project.live_link)}" target="_blank" rel="noopener noreferrer" class="slate-btn secondary">Live Demo ↗</a>`;
  }

  const badgeType = escapeHtml(project.type || 'Engineering Project');
  const badgeStatus = escapeHtml(project.status || 'Completed');

  slate.innerHTML = `
    <div class="slate-header">
      <span class="slate-tag">SPECIMEN // ${badgeType.toUpperCase()}</span>
      <button class="slate-close-btn" type="button" aria-label="Close">ESC ×</button>
    </div>
    
    <div style="display: flex; align-items: center; gap: 6px; margin-bottom: 6px; flex-wrap: wrap;">
      <span class="slate-badge badge-type">${badgeType}</span>
      <span class="slate-badge badge-live">${badgeStatus}</span>
    </div>

    <h3 class="slate-title">${escapeHtml(project.name)}</h3>
    <p class="slate-lead">${escapeHtml(project.summary || project.problem_statement || '')}</p>

    <div class="slate-ledger">
      <div class="ledger-row">
        <span class="ledger-key">STATUS</span>
        <span class="ledger-val">${escapeHtml(project.status || 'Completed / Deployed')}</span>
      </div>
      ${modelsList ? `
      <div class="ledger-row">
        <span class="ledger-key">INTELLIGENCE</span>
        <span class="ledger-val">${escapeHtml(modelsList)}</span>
      </div>` : ''}
      ${frameworksList ? `
      <div class="ledger-row">
        <span class="ledger-key">FRAMEWORKS</span>
        <span class="ledger-val">${escapeHtml(frameworksList)}</span>
      </div>` : ''}
      ${project.recent_git_activity ? `
      <div class="ledger-row" style="border-top: 1px dashed rgba(2,132,199,0.3); padding-top: 6px; margin-top: 4px;">
        <span class="ledger-key" style="color: #0284c7; font-weight: 600;">LATEST COMMIT</span>
        <span class="ledger-val" style="color: #111;">
          <strong>${escapeHtml(project.recent_git_activity.latest_commit_date)}</strong>: ${escapeHtml(project.recent_git_activity.latest_commit_message)}
        </span>
      </div>` : ''}
    </div>

    ${featuresListHtml ? `
    <div class="slate-section">
      <div class="slate-section-label">KEY CAPABILITIES</div>
      <ul class="slate-spec-list">${featuresListHtml}</ul>
    </div>` : ''}

    <div class="slate-actions-row">
      ${actionsHtml}
      <button type="button" class="slate-btn tertiary" id="backToProjectsBtn">← All Projects</button>
    </div>
  `;

  slate.querySelector('.slate-close-btn').addEventListener('click', clearGenUI);
  const backBtn = slate.querySelector('#backToProjectsBtn');
  if (backBtn) {
    backBtn.addEventListener('click', () => sendUserQuery('Show me your featured projects'));
  }

  genuiContainerEl.appendChild(slate);
}

// --------------------------------------------------------------------------
// 3. SKILLS TAXONOMY MATRIX (4-Quadrant Bento)
// --------------------------------------------------------------------------
function renderGenUISkillsMatrix(quadrants) {
  if (!quadrants || !Array.isArray(quadrants)) return;
  clearGenUI({ immediate: true });
  lastGenUICall = { type: 'skills', payload: quadrants };
  setGenUIOpen(true);

  const slate = document.createElement('div');
  slate.className = 'studio-slate slate-stagger';

  const groupsHtml = quadrants.map((q, idx) => `
    <div class="taxonomy-group">
      <div class="taxonomy-group-header">
        <span>0${idx + 1} //</span>
        <span>${escapeHtml(q.title.toUpperCase())}</span>
      </div>
      <div class="taxonomy-tags">
        ${(q.items || []).map(item => `
          <button class="slate-skill-tag" type="button" data-skill="${escapeHtml(item)}">${escapeHtml(item)}</button>
        `).join('')}
      </div>
    </div>
  `).join('<div class="slate-divider"></div>');

  slate.innerHTML = `
    <div class="slate-header">
      <span class="slate-tag">TAXONOMY // TECHNICAL PROFICIENCIES</span>
      <button class="slate-close-btn" type="button" aria-label="Close">ESC ×</button>
    </div>
    
    <h3 class="slate-title">Skills &amp; Architecture</h3>
    <p class="slate-lead">Interactive skill taxonomy. Click any technology to query real-world implementations.</p>
    
    <div class="slate-taxonomy-list">${groupsHtml}</div>
  `;

  slate.querySelectorAll('.slate-skill-tag').forEach(tag => {
    tag.addEventListener('click', () => {
      sendUserQuery(`Tell me about your experience and production projects using ${tag.dataset.skill}`);
    });
  });

  slate.querySelector('.slate-close-btn').addEventListener('click', clearGenUI);
  genuiContainerEl.appendChild(slate);
}

// --------------------------------------------------------------------------
// 4. CAREER EXPERIENCE CHRONOLOGY
// --------------------------------------------------------------------------
function renderGenUIExperienceTimeline(experience) {
  if (!experience) return;
  clearGenUI({ immediate: true });
  lastGenUICall = { type: 'experience', payload: experience };
  setGenUIOpen(true);

  const slate = document.createElement('div');
  slate.className = 'studio-slate slate-stagger';

  let list = [];
  if (experience.professional_experience) {
    experience.professional_experience.forEach(p => {
      const period = p.period || (p.duration ? `${p.duration.start} – ${p.duration.end}` : '2024 – Present');
      const desc = p.description || (p.responsibilities ? p.responsibilities.slice(0, 3).join(' · ') : '') || (p.client_exposure ? p.client_exposure.description : '');
      list.push({
        year: period,
        title: `${p.role} @ ${p.company}`,
        desc: desc
      });
    });
  } else if (experience.career_timeline) {
    experience.career_timeline.forEach(c => {
      list.push({ year: c.year, title: c.milestone, desc: c.description });
    });
  }

  const milestonesHtml = list.slice(0, 4).map((m, idx) => `
    <div class="slate-milestone-entry">
      <div class="milestone-meta-row">
        <span class="milestone-period">${escapeHtml(m.year)}</span>
        <span class="milestone-index">0${idx + 1}</span>
      </div>
      <h4 class="milestone-role">${escapeHtml(m.title)}</h4>
      <p class="milestone-narrative">${escapeHtml(m.desc)}</p>
    </div>
  `).join('<div class="slate-divider"></div>');

  slate.innerHTML = `
    <div class="slate-header">
      <span class="slate-tag">CHRONOLOGY // CAREER MILESTONES</span>
      <button class="slate-close-btn" type="button" aria-label="Close">ESC ×</button>
    </div>
    
    <h3 class="slate-title">Experience &amp; Track Record</h3>
    <p class="slate-lead">Professional history, voice AI specialization, and engineering impact.</p>
    
    <div class="slate-milestones-list">${milestonesHtml}</div>
  `;

  slate.querySelector('.slate-close-btn').addEventListener('click', clearGenUI);
  genuiContainerEl.appendChild(slate);
}

// --------------------------------------------------------------------------
// 5. VERIFIED CERTIFICATIONS
// --------------------------------------------------------------------------
function renderGenUICertifications(certs, isSingleCert = false) {
  if (!certs) return;
  clearGenUI({ immediate: true });
  lastGenUICall = { type: 'certifications', payload: certs, isSingleCert };
  setGenUIOpen(true);

  const slate = document.createElement('div');
  slate.className = 'studio-slate slate-stagger';

  const list = Array.isArray(certs) ? certs : (certs.certifications || certs.completed_certifications || [certs]);

  if (isSingleCert && list.length > 0) {
    const c = list[0];
    const certImg = c.image || '/static/assests/azure_ai_apps_and_agents_associate.png';
    const skillsHtml = (c.skills_gained || []).map(s => `<span class="slate-chip">${escapeHtml(s)}</span>`).join('');

    slate.innerHTML = `
      <div class="slate-header">
        <span class="slate-tag">ACCREDITATION // DIRECT SPECIFICATION</span>
        <button class="slate-close-btn" type="button" aria-label="Close">ESC ×</button>
      </div>
      
      <h3 class="slate-title">${escapeHtml(c.name || 'Verified Certification')}</h3>
      <div class="milestone-meta-row" style="margin-top: 4px; margin-bottom: 12px;">
        <span>${escapeHtml(c.provider || 'Accredited')} ${(c.earned_date || c.date) ? `· Earned ${escapeHtml(c.earned_date || c.date)}` : ''}</span>
        <span>${c.code ? escapeHtml(c.code) : 'VERIFIED'}</span>
      </div>

      <p class="slate-lead" style="font-size: 13.5px; line-height: 1.6; margin-bottom: 16px;">
        ${escapeHtml(c.importance || 'Official industry certification validating deep technical expertise and production delivery skills.')}
      </p>

      ${skillsHtml ? `
        <div style="margin-bottom: 16px;">
          <div style="font-size: 11px; text-transform: uppercase; letter-spacing: 0.08em; color: #94a3b8; margin-bottom: 8px;">Key Competencies</div>
          <div style="display: flex; flex-wrap: wrap; gap: 6px;">${skillsHtml}</div>
        </div>
      ` : ''}

      <div style="display: flex; gap: 12px; align-items: center; margin-top: 18px; flex-wrap: wrap;">
        ${(c.verify_url || c.link) ? `<a href="${escapeHtml(c.verify_url || c.link)}" target="_blank" rel="noopener noreferrer" class="slate-inline-link" style="font-size: 13px;">Official Credential Link ↗</a>` : ''}
        ${certImg ? `<button type="button" class="slate-inline-link show-on-tv-btn" data-image="${escapeHtml(certImg)}" data-title="${escapeHtml(c.name || '')}" style="background: none; border: none; padding: 0; cursor: pointer; font-size: 13px;">Lock on TV Screen ↗</button>` : ''}
      </div>
    `;
  } else {
    const certsHtml = list.slice(0, 4).map((c, idx) => {
      const certImg = c.image || null;
      return `
      <div class="slate-cert-entry">
        <div class="milestone-meta-row">
          <span>${escapeHtml(c.provider || c.issuer || 'Certified')} ${(c.earned_date || c.date) ? `· ${escapeHtml(c.earned_date || c.date)}` : ''}</span>
          <span>0${idx + 1}</span>
        </div>
        <h4 class="milestone-role">${escapeHtml(c.name || c.title)}</h4>
        <div style="display: flex; gap: 12px; align-items: center; margin-top: 6px; flex-wrap: wrap;">
          ${(c.verify_url || c.link) ? `<a href="${escapeHtml(c.verify_url || c.link)}" target="_blank" rel="noopener noreferrer" class="slate-inline-link">Verify Credential ↗</a>` : ''}
          ${certImg ? `<button type="button" class="slate-inline-link show-on-tv-btn" data-image="${escapeHtml(certImg)}" data-title="${escapeHtml(c.name || c.title)}" style="background: none; border: none; padding: 0; cursor: pointer;">Display on TV Screen ↗</button>` : ''}
        </div>
      </div>
    `;
    }).join('<div class="slate-divider"></div>');

    slate.innerHTML = `
      <div class="slate-header">
        <span class="slate-tag">CREDENTIALS // ACCREDITATIONS</span>
        <button class="slate-close-btn" type="button" aria-label="Close">ESC ×</button>
      </div>
      
      <h3 class="slate-title">Verified Certifications</h3>
      <p class="slate-lead">Cycling verified certificate images on the robot's TV monitor. Click any credential to display it directly.</p>
      
      <div class="slate-certs-list">${certsHtml}</div>
    `;
  }

  slate.querySelectorAll('.show-on-tv-btn').forEach(btn => {
    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      const imgUrl = btn.dataset.image || '/static/assests/azure_ai_apps_and_agents_associate.png';
      const title = btn.dataset.title || 'AZURE AI AGENTS ASSOCIATE';
      AvatarController.displayImage(imgUrl, title, true);
    });
  });

  slate.querySelector('.slate-close-btn').addEventListener('click', clearGenUI);
  genuiContainerEl.appendChild(slate);
}

// 6. CONTACT INQUIRY SLATE (Agentic Dispatch)
// --------------------------------------------------------------------------
function renderGenUIContactModal() {
  clearGenUI({ immediate: true });
  lastGenUICall = { type: 'contact', payload: null };
  setGenUIOpen(true);

  const slate = document.createElement('div');
  slate.className = 'studio-slate slate-stagger';

  slate.innerHTML = `
    <div class="slate-header">
      <span class="slate-tag">DISPATCH // AGENTIC INQUIRY</span>
      <button class="slate-close-btn" type="button" aria-label="Close">ESC ×</button>
    </div>
    
    <h3 class="slate-title">Inquire with Pradeep</h3>
    <p class="slate-lead">Send a direct message or request Pradeep's resume PDF to your inbox.</p>

    <form class="slate-form" id="contactAgentForm">
      <div class="slate-form-group">
        <label class="slate-form-label" for="contactSenderEmail">YOUR EMAIL ADDRESS</label>
        <input class="slate-input" id="contactSenderEmail" name="email" type="email" inputmode="email" autocomplete="email" autocorrect="off" autocapitalize="none" spellcheck="false" enterkeyhint="next" placeholder="name@company.com" required />
      </div>
      <div class="slate-form-group">
        <label class="slate-form-label" for="contactSenderMsg">MESSAGE OR INQUIRY</label>
        <textarea class="slate-textarea" id="contactSenderMsg" name="message" rows="2" enterkeyhint="send" placeholder="Hi Pradeep, I would like to discuss Voice AI / Agentic systems..." required></textarea>
      </div>
      <div class="slate-form-status" id="contactAgentStatus" role="status" aria-live="polite"></div>
      <div class="slate-actions-row" style="margin-top: 4px;">
        <button type="submit" class="slate-btn primary" id="contactDispatchBtn">Send Message ↗</button>
        <button type="button" class="slate-btn secondary" id="contactResumeBtn">Send Resume ↗</button>
      </div>
    </form>

    <div class="slate-divider"></div>

    <div class="slate-ledger" style="margin-top: 10px; margin-bottom: 8px;">
      <div class="ledger-row">
        <span class="ledger-key">DIRECT EMAIL</span>
        <span class="ledger-val"><a href="mailto:selladuraipradeep@gmail.com" style="color: #111; text-decoration: underline;">selladuraipradeep@gmail.com</a></span>
      </div>
      <div class="ledger-row">
        <span class="ledger-key">LOCATION</span>
        <span class="ledger-val">India (Open to Global Remote)</span>
      </div>
      <div class="ledger-row">
        <span class="ledger-key">CHANNELS</span>
        <span class="ledger-val">
          <a href="https://www.linkedin.com/in/pradeepselladurai/" target="_blank" rel="noopener noreferrer" style="color: #0369a1; text-decoration: none; margin-right: 8px;">LinkedIn ↗</a>
          <a href="https://github.com/Cyberpradeep" target="_blank" rel="noopener noreferrer" style="color: #0369a1; text-decoration: none;">GitHub ↗</a>
        </span>
      </div>
    </div>
  `;

  slate.querySelector('.slate-close-btn').addEventListener('click', clearGenUI);

  const contactForm = slate.querySelector('#contactAgentForm');
  const emailInput = slate.querySelector('#contactSenderEmail');
  const msgInput = slate.querySelector('#contactSenderMsg');
  const statusEl = slate.querySelector('#contactAgentStatus');
  const dispatchBtn = slate.querySelector('#contactDispatchBtn');
  const resumeBtn = slate.querySelector('#contactResumeBtn');

  function showStatus(text, type = 'info') {
    statusEl.textContent = text;
    statusEl.className = 'slate-form-status is-visible' + (type === 'error' ? ' is-error' : (type === 'success' ? ' is-success' : ''));
  }

  emailInput.addEventListener('input', () => emailInput.removeAttribute('aria-invalid'));
  msgInput.addEventListener('input', () => msgInput.removeAttribute('aria-invalid'));

  contactForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const email = (emailInput.value || '').trim();
    const msg = (msgInput.value || '').trim();

    if (!email || !email.includes('@')) {
      emailInput.setAttribute('aria-invalid', 'true');
      showStatus('Please provide a valid email address.', 'error');
      emailInput.focus();
      return;
    }
    if (msg.length < 3) {
      msgInput.setAttribute('aria-invalid', 'true');
      showStatus('Please include a brief message (at least 3 characters).', 'error');
      msgInput.focus();
      return;
    }

    showStatus('Sending your message...', 'info');
    dispatchBtn.disabled = true;
    dispatchBtn.style.opacity = '0.6';

    try {
      const res = await fetch('/api/contact', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, message: msg })
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok && data.ok) {
        showStatus(data.message || 'Message delivered to Pradeep.', 'success');
        msgInput.value = '';
      } else {
        showStatus(data.detail || 'Could not send message right now. Use direct email below.', 'error');
      }
    } catch (_) {
      showStatus('Network error while sending message. Please try again.', 'error');
    } finally {
      dispatchBtn.disabled = false;
      dispatchBtn.style.opacity = '1';
    }
  });

  resumeBtn.addEventListener('click', async () => {
    const email = (emailInput.value || '').trim();
    if (!email || !email.includes('@')) {
      emailInput.setAttribute('aria-invalid', 'true');
      showStatus('Please enter a valid email address above to receive the resume.', 'error');
      emailInput.focus();
      return;
    }

    showStatus('Sending resume PDF...', 'info');
    resumeBtn.disabled = true;
    resumeBtn.style.opacity = '0.6';

    try {
      const res = await fetch('/api/resume', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email })
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok && data.ok) {
        showStatus(data.message || `Resume sent to ${email}.`, 'success');
      } else {
        showStatus(data.detail || 'Unable to send resume right now.', 'error');
      }
    } catch (_) {
      showStatus('Network error while sending resume. Please try again.', 'error');
    } finally {
      resumeBtn.disabled = false;
      resumeBtn.style.opacity = '1';
    }
  });

  genuiContainerEl.appendChild(slate);
}

// --------------------------------------------------------------------------
// 6. LIVE GITHUB ACTIVITY & OPEN SOURCE SLATE
// --------------------------------------------------------------------------
function renderGenUIGitHubActivity(payload) {
  if (!payload) return;
  clearGenUI({ immediate: true });
  lastGenUICall = { type: 'github_activity', payload };
  setGenUIOpen(true);

  const slate = document.createElement('div');
  slate.className = 'studio-slate slate-stagger';

  const repos = payload.latest_repos || [];
  const openSource = payload.open_source_contributions || [];
  const pushes = payload.recent_pushes || [];

  const reposHtml = repos.slice(0, 4).map(r => `
    <div class="ledger-row" style="margin-bottom: 6px;">
      <span class="ledger-key" style="font-weight: 600; color: #111;">
        <a href="${escapeHtml(r.github_url)}" target="_blank" rel="noopener noreferrer" style="color: #0284c7; text-decoration: none;">
          ${escapeHtml(r.name)} ↗
        </a>
      </span>
      <span class="ledger-val" style="font-size: 11px;">
        <span class="slate-badge badge-metric" style="padding: 1px 6px; font-size: 10px;">${escapeHtml(r.language || 'Code')}</span>
        ${escapeHtml(r.pushed_at || '')}
      </span>
    </div>
  `).join('');

  const osHtml = openSource.length > 0 ? openSource.slice(0, 3).map(os => `
    <li style="margin-bottom: 4px;">
      <strong style="color: #0284c7;">${escapeHtml(os.type)}:</strong> 
      <a href="${escapeHtml(os.url || 'https://github.com/' + os.repo)}" target="_blank" rel="noopener noreferrer" style="color: #111; text-decoration: underline;">
        ${escapeHtml(os.repo)}
      </a>
      ${os.title ? `— <em>${escapeHtml(os.title.slice(0, 60))}...</em>` : ''}
      <span style="color: #888; font-size: 11px;">(${escapeHtml(os.date)})</span>
    </li>
  `).join('') : '<li>Active open-source contributor on GitHub</li>';

  const commitsHtml = pushes.slice(0, 3).map(p => `
    <div class="ledger-row">
      <span class="ledger-key" style="color: #555;">${escapeHtml(p.repo.replace('Cyberpradeep/', ''))}</span>
      <span class="ledger-val" style="font-size: 11px;"><strong>${escapeHtml(p.date)}</strong>: ${escapeHtml(p.latest_commit)}</span>
    </div>
  `).join('');

  slate.innerHTML = `
    <div class="slate-header">
      <span class="slate-tag">TELEMETRY // GITHUB REAL-TIME</span>
      <button class="slate-close-btn" type="button" aria-label="Close">ESC ×</button>
    </div>
    
    <div style="display: flex; align-items: center; gap: 6px; margin-bottom: 8px;">
      <span class="slate-badge badge-live">● LIVE SYNCED</span>
      <span class="slate-badge badge-metric">@Cyberpradeep</span>
    </div>

    <h3 class="slate-title">Recent Code &amp; Contributions</h3>
    <p class="slate-lead">Real-time commit chronology and open-source contributions directly from GitHub.</p>

    ${reposHtml ? `
    <div class="slate-section" style="margin-top: 10px;">
      <div class="slate-section-label">ACTIVE REPOSITORIES (PUSH CHRONOLOGY)</div>
      <div class="slate-ledger">${reposHtml}</div>
    </div>` : ''}

    ${openSource.length > 0 ? `
    <div class="slate-section" style="margin-top: 10px;">
      <div class="slate-section-label">OPEN-SOURCE CONTRIBUTIONS</div>
      <ul class="slate-spec-list">${osHtml}</ul>
    </div>` : ''}

    ${commitsHtml ? `
    <div class="slate-section" style="margin-top: 10px;">
      <div class="slate-section-label">LATEST CODE COMMITS</div>
      <div class="slate-ledger">${commitsHtml}</div>
    </div>` : ''}

    <div class="slate-actions-row" style="margin-top: 16px;">
      <a href="https://github.com/Cyberpradeep" target="_blank" rel="noopener noreferrer" class="slate-btn primary">Visit GitHub Profile ↗</a>
      <button type="button" class="slate-btn tertiary" id="backToProjectsFromGitBtn">← View Projects</button>
    </div>
  `;

  slate.querySelector('.slate-close-btn').addEventListener('click', clearGenUI);
  const backBtn = slate.querySelector('#backToProjectsFromGitBtn');
  if (backBtn) {
    backBtn.addEventListener('click', () => sendUserQuery('Show me your featured projects'));
  }

  genuiContainerEl.appendChild(slate);
}
function resetInactivityWatchdog() {}
function dismissIdleStream() {}

// ==========================================================================
// STAGE 2: TRACE INSPECTOR & JD FIT ANALYZER
// ==========================================================================
function updateTraceInspector(trace) {
  if (!trace || !traceBodyEl) return;
  if (traceToggleBtn) traceToggleBtn.classList.add('has-trace');

  const track = escapeHtml(trace.track || 'text');
  const latency = typeof trace.latency_ms === 'number' ? `${trace.latency_ms} ms` : 'Live stream';
  const model = escapeHtml(trace.model || (track === 'voice' ? 'gemini-live' : 'groq'));
  const state = escapeHtml(trace.state || 'complete');
  const tools = Array.isArray(trace.tools_called) ? trace.tools_called : [];
  const okfIds = Array.isArray(trace.okf_nodes_retrieved) ? trace.okf_nodes_retrieved : [];

  const toolsHtml = tools.length
    ? tools.map(t => `<span class="trace-chip">${escapeHtml(t)}</span>`).join('')
    : '<span class="trace-chip">none</span>';

  const okfHtml = okfIds.length
    ? okfIds.map(id => `<span class="trace-chip">${escapeHtml(id)}</span>`).join('')
    : '<span class="trace-chip">0 retrieved</span>';

  traceBodyEl.innerHTML = `
    <div class="trace-grid">
      <div class="trace-metric-box">
        <span class="trace-metric-label">Track</span>
        <span class="trace-metric-value">${track}</span>
      </div>
      <div class="trace-metric-box">
        <span class="trace-metric-label">Measured Latency</span>
        <span class="trace-metric-value">${escapeHtml(latency)}</span>
      </div>
      <div class="trace-metric-box">
        <span class="trace-metric-label">Model</span>
        <span class="trace-metric-value">${model}</span>
      </div>
      <div class="trace-metric-box">
        <span class="trace-metric-label">State</span>
        <span class="trace-metric-value">${state}</span>
      </div>
    </div>
    <div class="trace-section-label">Tools Invoked</div>
    <div class="trace-chips">${toolsHtml}</div>
    <div class="trace-section-label">OKF Nodes Retrieved</div>
    <div class="trace-chips">${okfHtml}</div>
  `;
}

function renderGenUIFitAnalyzer() {
  clearGenUI({ immediate: true });
  lastGenUICall = { type: 'fit_analyzer' };
  setGenUIOpen(true);

  const slate = document.createElement('div');
  slate.className = 'studio-slate slate-stagger';
  slate.innerHTML = `
    <div class="slate-header">
      <span class="slate-tag">EVALUATION // PUBLIC OKF ROLE FIT</span>
      <button class="slate-close-btn" type="button" aria-label="Close">ESC ×</button>
    </div>

    <h3 class="slate-title">Role Fit Analyzer</h3>
    <p class="slate-lead">Paste a job description or role requirements to benchmark Pradeep's verified OKF graph — strengths and real gaps included.</p>

    <form id="fitAnalyzeForm" novalidate>
      <div class="fit-form-field">
        <label for="fitJdInput" style="font-size: 12px; font-weight: 600;">Job Description or Requirements</label>
        <span id="fitJdHint" class="fit-form-hint">Minimum 10 characters. Evaluated strictly against public verified records.</span>
        <textarea
          id="fitJdInput"
          class="fit-textarea"
          name="jd_text"
          required
          minlength="10"
          maxlength="8000"
          aria-describedby="fitJdHint"
          placeholder="e.g. Looking for an AI Engineer experienced with LangGraph, real-time Voice AI (LiveKit/Pipecat), Python, and sandboxed tool execution..."
        ></textarea>
        <div id="fitJdError" class="fit-error-msg">Error: Enter at least 10 characters describing the role.</div>
      </div>
      <div class="slate-actions-row">
        <button id="fitSubmitBtn" type="submit" class="slate-btn primary">Analyze Role Fit</button>
      </div>
    </form>
    <div id="fitResultBox" class="fit-result-box" aria-live="polite"></div>
  `;

  slate.querySelector('.slate-close-btn').addEventListener('click', clearGenUI);
  const form = slate.querySelector('#fitAnalyzeForm');
  const textarea = slate.querySelector('#fitJdInput');
  const submitBtn = slate.querySelector('#fitSubmitBtn');
  const resultBox = slate.querySelector('#fitResultBox');

  const syncAriaValidity = () => {
    const valid = textarea.checkValidity();
    textarea.classList.toggle('user-invalid-fallback', !valid);
    textarea.setAttribute('aria-invalid', valid ? 'false' : 'true');
    textarea.setAttribute('aria-describedby', valid ? 'fitJdHint' : 'fitJdHint fitJdError');
  };

  textarea.addEventListener('blur', () => {
    if (textarea.value.length > 0) syncAriaValidity();
  });

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    syncAriaValidity();
    if (!textarea.checkValidity()) {
      textarea.focus();
      return;
    }

    submitBtn.disabled = true;
    submitBtn.textContent = 'Analyzing OKF...';
    resultBox.innerHTML = '<p class="trace-empty">Cross-referencing OKF nodes &amp; verified artifacts...</p>';

    try {
      const res = await fetch('/api/fit-analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          jd_text: textarea.value.trim(),
          session_id: (geminiClient && geminiClient.sessionId) || null
        })
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok || !data.ok || !data.analysis) {
        resultBox.innerHTML = `<p class="trace-empty" style="color:#b91c1c;">${escapeHtml(data.detail || 'Analysis failed.')}</p>`;
        return;
      }

      const a = data.analysis;
      updateTraceInspector({
        track: 'fit-analyzer',
        latency_ms: a.latency_ms,
        model: 'groq-okf',
        tools_called: ['analyze_role_fit'],
        okf_nodes_retrieved: a.okf_nodes_retrieved || [],
        state: 'complete'
      });

      const evidenceHtml = (a.matched_evidence || []).map(item => `
        <li style="margin-bottom:6px;">
          <strong>${escapeHtml(item.requirement || '')}:</strong> ${escapeHtml(item.proof || '')}
          ${item.okf_id ? `<span class="trace-chip" style="margin-left:4px;">${escapeHtml(item.okf_id)}</span>` : ''}
        </li>
      `).join('');

      const gapsHtml = (a.gaps_or_ramps || []).map(g => `<li>${escapeHtml(g)}</li>`).join('');
      const divesHtml = (a.recommended_deep_dives || []).map(d => `<button type="button" class="slate-chip fit-dive-btn" data-proj="${escapeHtml(d)}">${escapeHtml(d)} ↗</button>`).join('');

      resultBox.innerHTML = `
        <span class="fit-tier-pill">${escapeHtml(a.fit_tier || 'Evaluated')} · ${escapeHtml(a.target_role || 'Target Role')}</span>
        <p class="slate-lead" style="margin-bottom: 10px;">${escapeHtml(a.summary || '')}</p>
        ${evidenceHtml ? `<div class="trace-section-label">Verified OKF Evidence</div><ul class="slate-spec-list">${evidenceHtml}</ul>` : ''}
        ${gapsHtml ? `<div class="trace-section-label">Gaps &amp; Ramp Areas</div><ul class="slate-spec-list">${gapsHtml}</ul>` : ''}
        ${divesHtml ? `<div class="trace-section-label">Inspect Next</div><div class="trace-chips">${divesHtml}</div>` : ''}
      `;

      resultBox.querySelectorAll('.fit-dive-btn').forEach(btn => {
        btn.addEventListener('click', () => {
          sendUserQuery(`Tell me about your ${btn.dataset.proj} project in detail`, false);
        });
      });
    } catch (_) {
      resultBox.innerHTML = '<p class="trace-empty" style="color:#b91c1c;">Network error reaching fit analyzer.</p>';
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = 'Analyze Role Fit';
    }
  });

  genuiContainerEl.appendChild(slate);
  setTimeout(() => textarea.focus(), 60);
}

// ==========================================================================
// QUERY DISPATCHER
// ==========================================================================
let latestTextRequestId = 0;

function sendUserQuery(text, preserveGenUI = false) {
  const query = (text || '').trim();
  if (!query) return;

  // Cleanly pause active voice session when interacting via text or UI chips so open mic doesn't collide
  if (isVoiceActive || (geminiClient && geminiClient.isConnectingOrConnected())) {
    pauseVoiceForTextMode();
  }

  const reqId = ++latestTextRequestId;
  handleNewUserTurn(query, preserveGenUI);

  function handleQueryFailure(reason) {
    if (reqId !== latestTextRequestId) return;
    console.error('[TEXT] Query failed:', reason);
    if (activeStatementEl && activeStatementEl.textContent === 'Synthesizing response...') {
      activeStatementEl.textContent = 'Unable to reach the AI pipeline right now. Please try again in a moment.';
      activeStatementEl.classList.remove('is-medium-text', 'is-long-text');
    }
    AvatarController.setAvatarState(isVoiceActive ? 'listening' : 'idle');
    AvatarController.setSpeaking(false);
  }

  // Send typed query to backend (routes to Gemini Live voice if active, or Groq text agent if idle)
  async function postQuery(attempt = 1) {
    if (reqId !== latestTextRequestId) return;
    try {
      const res = await fetch('/text', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          text: query,
          session_id: geminiClient.sessionId
        })
      });
      if (reqId !== latestTextRequestId) return;

      if ((res.status === 409 || res.status >= 500) && attempt < 3) {
        console.warn(`[TEXT] Retrying in 1s (attempt ${attempt}/3, status ${res.status})...`);
        setTimeout(() => postQuery(attempt + 1), 1000);
      } else if (res.ok) {
        const data = await res.json();
        if (reqId !== latestTextRequestId) return;
        if (data && data.trace) {
          updateTraceInspector(data.trace);
        }
        // Fallback in case SSE channel is disconnected or lagged
        if (activeStatementEl && activeStatementEl.textContent === 'Synthesizing response...') {
          if (data && data.response) {
            handleAssistantStreamChunk(data.response, true);
            AvatarController.setAvatarState(isVoiceActive ? 'listening' : 'idle');
          } else {
            handleQueryFailure('Empty response payload from /text');
          }
        }
      } else {
        handleQueryFailure(`HTTP ${res.status} ${res.statusText}`);
      }
    } catch (err) {
      if (reqId !== latestTextRequestId) return;
      console.error('[TEXT] Network error sending query:', err);
      if (attempt < 3) {
        setTimeout(() => postQuery(attempt + 1), 1200);
      } else {
        handleQueryFailure(err);
      }
    }
  }

  postQuery();
}

// ==========================================================================
// VOICE BUTTON UI STATE
// ==========================================================================
function updateVoiceButtonUI(isPaused = false) {
  if (isVoiceActive) {
    hasEverEngaged = true;
  }
  const isStandby = !isVoiceActive && (isPaused || hasEverEngaged);

  if (talkBtn) {
    talkBtn.classList.toggle('is-active', isVoiceActive);
    talkBtn.classList.toggle('is-standby', isStandby);
    const label = isVoiceActive ? 'Pause voice' : 'Resume voice';
    talkBtn.title = label;
    talkBtn.setAttribute('aria-label', label);
    if (talkBtnTextEl) {
      talkBtnTextEl.textContent = label;
    }
  }

  if (isVoiceActive) {
    setVoiceStatus('Listening…', true);
  } else if (isStandby) {
    setVoiceStatus('Paused', false);
  }

  if (stopVoiceBtn) {
    stopVoiceBtn.classList.toggle('is-hidden', !(isVoiceActive || isStandby));
  }
}

// ==========================================================================
// EVENT LISTENERS
// ==========================================================================
function setupEventListeners() {
  // --- Silent Browse Entry ---
  window.addEventListener('session:explore_silent', () => {
    preferredIdleMode = 'text';
    isVoiceActive = false;
    AvatarController.setVoiceActive(false);
    AvatarController.setAvatarState('idle');
    setDockMode('text');
  });

  // --- Session Ignition: Unlocking audio and initiating auto-greet ---
  window.addEventListener('session:unlock_audio', () => {
    console.log('[AUTOGREET] AudioContext unlocked via user gesture');
    mediaHandler.initializeAudio();
    soundFX.init();
  });

  window.addEventListener('session:start_greet', async () => {
    console.log('[AUTOGREET] Connecting to Gemini Live session for auto-greeting...');
    mediaHandler.initializeAudio();

    // Voice-first: activate voice session and remember voice as preferred idle mode
    preferredIdleMode = 'voice';
    isVoiceActive = true;
    AvatarController.setVoiceActive(true);
    updateVoiceButtonUI();
    setDockMode('voice');
    setVoiceStatus('Connecting…', true);

    if (!geminiClient.isConnected()) {
      geminiClient.connect();
    }

    AvatarController.setAvatarState('listening');
    if (activeStatementEl) {
      activeStatementEl.textContent = "Connecting voice...";
      activeStatementEl.classList.remove('is-medium-text', 'is-long-text');
    }

    try {
      await mediaHandler.startAudio((pcm16Data) => {
        if (geminiClient.isConnected()) {
          geminiClient.sendAudio(pcm16Data);
        }
      });
    } catch (err) {
      handleMicStartFailure(err, { isAutoGreet: true });
    }
  });

  // --- Mode Switching (Voice ⇄ Text) ---
  if (switchToTextBtn) {
    switchToTextBtn.addEventListener('click', () => {
      soundFX.playRelayClick();
      pauseVoiceForTextMode();
      if (textInputEl) {
        setTimeout(() => textInputEl.focus(), 120);
      }
    });
  }

  if (idleSwitchToTextBtn) {
    idleSwitchToTextBtn.addEventListener('click', () => {
      soundFX.playRelayClick();
      preferredIdleMode = 'text';
      setDockMode('text', { focusInput: true });
    });
  }

  if (idleTalkBtn) {
    idleTalkBtn.addEventListener('click', () => {
      preferredIdleMode = 'voice';
      startVoiceSession();
    });
  }

  // --- Voice-to-Voice Toggle ---
  if (talkBtn) {
    talkBtn.addEventListener('click', async () => {
      if (!isVoiceActive) {
        await startVoiceSession();
      } else {
        soundFX.playRelayClick();
        isVoiceActive = false;
        AvatarController.setVoiceActive(false);
        mediaHandler.stopAudio();
        mediaHandler.stopAudioPlayback();
        geminiClient.disconnect({ paused: true });
        AvatarController.setAvatarState('idle');
        AvatarController.setSpeaking(false);
        updateVoiceButtonUI(true);
        resetInactivityWatchdog();
      }
    });
  }

  if (stopVoiceBtn) {
    stopVoiceBtn.addEventListener('click', () => {
      soundFX.playRelayClick();
      endVoiceSession();
    });
  }

  if (mobileTranscriptToggleBtn) {
    mobileTranscriptToggleBtn.addEventListener('click', () => {
      soundFX.playSubtleTap();
      const next = !editorialColumnEl?.classList.contains('is-mobile-expanded');
      setMobileTranscriptExpanded(next);
    });
  }

  // --- Text Input (Polished UX) ---
  if (sendBtn && textInputEl) {
    textInputEl.addEventListener('input', syncSendBtnState);
    syncSendBtnState();

    sendBtn.addEventListener('click', () => {
      const query = textInputEl.value.trim();
      if (!query) {
        startVoiceSession();
        return;
      }
      soundFX.playSubtleTap();
      sendUserQuery(query);
      textInputEl.value = '';
      syncSendBtnState();
    });

    textInputEl.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
        e.preventDefault();
        soundFX.playSubtleTap();
        const query = textInputEl.value.trim();
        if (!query) return;
        sendUserQuery(query);
        textInputEl.value = '';
        syncSendBtnState();
      }
    });
  }

  // --- Contact Modal ---
  if (contactModalBtn) {
    contactModalBtn.addEventListener('click', () => {
      soundFX.playSubtleTap();
      renderGenUIContactModal();
    });
  }

  // --- Inactivity Watchdog: Start 22s countdown only after 3D stage is ready ---
  window.addEventListener('stage:ready', () => {
    resetInactivityWatchdog();
  });

  // Fallback if avatar was already initialized & dismissed
  const loadingOverlayEl = document.getElementById('loadingOverlay');
  if (loadingOverlayEl && loadingOverlayEl.classList.contains('is-hidden')) {
    resetInactivityWatchdog();
  }

  // (SFX operates automatically via procedural Web Audio synthesizer)

  // --- Mobile Menu Popover Actions ---
  const closeMobileMenu = () => {
    if (mobileNavMenuEl && typeof mobileNavMenuEl.hidePopover === 'function') {
      try { mobileNavMenuEl.hidePopover(); } catch (_) {}
    } else if (mobileNavMenuEl) {
      mobileNavMenuEl.classList.remove(':popover-open');
    }
  };
  if (mobileMenuBtn && mobileNavMenuEl && !Object.hasOwn(HTMLElement.prototype, 'popover')) {
    mobileMenuBtn.addEventListener('click', () => mobileNavMenuEl.classList.toggle(':popover-open'));
  }
  if (mobileFitBtn) {
    mobileFitBtn.addEventListener('click', () => {
      soundFX.playSubtleTap();
      closeMobileMenu();
      renderGenUIFitAnalyzer();
    });
  }
  if (mobileContactBtn) {
    mobileContactBtn.addEventListener('click', () => {
      soundFX.playSubtleTap();
      closeMobileMenu();
      renderGenUIContactModal();
    });
  }

  // --- JD Fit Analyzer Nav Button ---
  if (fitAnalyzerNavBtn) {
    fitAnalyzerNavBtn.addEventListener('click', () => {
      soundFX.playSubtleTap();
      renderGenUIFitAnalyzer();
    });
  }

  // --- Trace Popover Feature Fallback (if browser lacks native Popover API) ---
  if (traceToggleBtn && traceDrawerEl && !Object.hasOwn(HTMLElement.prototype, 'popover')) {
    traceToggleBtn.addEventListener('click', () => {
      traceDrawerEl.classList.toggle(':popover-open');
    });
  }




  // --- Mobile Virtual Keyboard Viewport Height Tracker ---
  if (window.visualViewport) {
    const handleVisualViewportResize = () => {
      const vh = window.visualViewport.height;
      document.documentElement.style.setProperty('--viewport-height', `${vh}px`);
    };
    window.visualViewport.addEventListener('resize', handleVisualViewportResize);
    window.visualViewport.addEventListener('scroll', handleVisualViewportResize);
    handleVisualViewportResize();
  }

  // --- Click Outside to Dismiss GenUI Slate ---
  document.addEventListener('pointerdown', (e) => {
    if (!document.body.classList.contains('has-genui-open')) return;
    // Don't close if clicked inside the GenUI container or on navigation/dock controls
    if (e.target.closest('#genuiContainer') || 
        e.target.closest('.bottom-dock') || 
        e.target.closest('.topbar') || 
        e.target.closest('#convHistory')) {
      return;
    }
    clearGenUI();
  });

  // --- Global Keyboard Shortcuts ---
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      clearGenUI();
    }
  });
}

// Start
window.displayCertification = () => {
  AvatarController.displayImage('/static/assests/azure_ai_apps_and_agents_associate.png', 'AZURE AI AGENTS ASSOCIATE');
};

document.addEventListener('DOMContentLoaded', init);
