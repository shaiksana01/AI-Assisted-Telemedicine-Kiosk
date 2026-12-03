// Main Interactive JS for AI-Assisted Telemedicine Kiosk
// Handles language preference, TTS Listen Screen button, browser SpeechSynthesis fallback,
// symptom helper chips, and kiosk inactivity auto-logout.

let currentAudio = null;
let isAudioPlaying = false;
let inactivityTimer = null;
let defaultListenLabel = "Listen";
const INACTIVITY_TIMEOUT_MS = 10 * 60 * 1000; // 10 minutes auto-logout for kiosk

document.addEventListener("DOMContentLoaded", () => {
    const listenLabelEl = document.getElementById("listenLabel");
    if (listenLabelEl && listenLabelEl.innerText.trim()) {
        defaultListenLabel = listenLabelEl.innerText.trim();
    }
    // 1. Language synchronization
    const langSelect = document.querySelector('select[name="language"]');
    if (langSelect) {
        langSelect.addEventListener("change", (e) => {
            if (e.target.value) {
                try {
                    localStorage.setItem("kiosk_preferred_language", e.target.value);
                } catch (err) {}
            }
        });
    }

    // 2. Tabs Functionality
    const tabBtns = document.querySelectorAll(".tab-btn");
    tabBtns.forEach(btn => {
        btn.addEventListener("click", () => {
            const target = btn.getAttribute("data-tab");
            const parent = btn.closest(".tabs-wrapper") || document;
            
            parent.querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
            parent.querySelectorAll(".tab-content").forEach(c => c.classList.remove("active"));
            
            btn.classList.add("active");
            const targetEl = parent.querySelector(`#${target}`);
            if (targetEl) targetEl.classList.add("active");
        });
    });

    // 3. Symptom Helper Chips
    const chips = document.querySelectorAll(".chip-btn");
    const symptomArea = document.getElementById("symptom_text");
    chips.forEach(chip => {
        chip.addEventListener("click", () => {
            chip.classList.toggle("selected");
            const val = chip.getAttribute("data-val");
            if (symptomArea && val) {
                const items = symptomArea.value
                    .split(",")
                    .map(s => s.trim())
                    .filter(Boolean);
                if (chip.classList.contains("selected")) {
                    if (!items.some(item => item.toLowerCase() === val.toLowerCase())) {
                        items.push(val);
                    }
                } else {
                    const idx = items.findIndex(item => item.toLowerCase() === val.toLowerCase());
                    if (idx !== -1) items.splice(idx, 1);
                }
                symptomArea.value = items.join(", ");
            }
        });
    });

    // 4. Kiosk Inactivity Auto-Logout
    resetInactivityTimer();
    ["click", "touchstart", "mousemove", "keydown", "scroll"].forEach(evt => {
        window.addEventListener(evt, resetInactivityTimer, { passive: true });
    });
});

function resetInactivityTimer() {
    if (inactivityTimer) clearTimeout(inactivityTimer);
    inactivityTimer = setTimeout(() => {
        const body = document.body;
        // Only trigger auto-logout if in patient/doctor session (check for logout link in header)
        const hasLogoutLink = document.querySelector('a[href*="logout"]');
        if (hasLogoutLink) {
            console.warn("Kiosk session timed out due to inactivity. Returning to home.");
            window.location.href = "/logout?reason=timeout";
        }
    }, INACTIVITY_TIMEOUT_MS);
}

// ------------------------------------------------------------------------------
// PERSISTENT LISTEN BUTTON (OpenAI TTS + Browser SpeechSynthesis Fallback)
// ------------------------------------------------------------------------------

async function listenToActiveScreen() {
    const btn = document.getElementById("btnListenScreen");
    const icon = document.getElementById("listenIcon");
    const label = document.getElementById("listenLabel");

    // If already playing, stop audio immediately
    if (isAudioPlaying) {
        stopAudioPlayback();
        return;
    }

    const langCode = document.body.getAttribute("data-lang-code") || "en";
    const currentLang = document.body.getAttribute("data-lang") || "English";

    // Extract text from active main content
    const mainEl = document.getElementById("mainContentArea") || document.body;
    // Clone node and strip script/style tags
    const clone = mainEl.cloneNode(true);
    clone.querySelectorAll("script, style, button, input, textarea, select, noscript").forEach(el => el.remove());
    let cleanText = clone.innerText.replace(/\s+/g, " ").trim();

    if (!cleanText) {
        cleanText = "Welcome to the AI-Assisted Telemedicine Kiosk. Please select an option to begin.";
    }

    // Limit length for crisp TTS prompt (take primary 350 chars)
    if (cleanText.length > 350) {
        cleanText = cleanText.substring(0, 350) + "...";
    }

    setListenButtonState(true);

    try {
        // Step 1: Attempt server-side OpenAI TTS API
        const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute("content") || "";
        const res = await fetch("/api/speech/tts", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-CSRF-Token": csrfToken
            },
            body: JSON.stringify({ text: cleanText, language: langCode, voice: "alloy" })
        });

        if (res.ok) {
            const blob = await res.blob();
            const audioUrl = URL.createObjectURL(blob);
            currentAudio = new Audio(audioUrl);

            currentAudio.onended = () => {
                setListenButtonState(false);
                currentAudio = null;
            };
            currentAudio.onerror = () => {
                fallbackToBrowserSpeech(cleanText, langCode);
            };

            await currentAudio.play();
            return;
        } else {
            console.log("Server TTS unavailable, falling back to browser SpeechSynthesis.");
            fallbackToBrowserSpeech(cleanText, langCode);
        }
    } catch (err) {
        console.warn("TTS network issue, invoking browser SpeechSynthesis fallback:", err);
        fallbackToBrowserSpeech(cleanText, langCode);
    }
}

function fallbackToBrowserSpeech(text, langCode) {
    if (!('speechSynthesis' in window)) {
        setListenButtonState(false);
        alert("Text-to-speech audio is not supported in this browser.");
        return;
    }

    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    
    // Map language code to BCP 47 locale
    const localeMap = {
        "en": "en-IN",
        "hi": "hi-IN",
        "kn": "kn-IN",
        "te": "te-IN"
    };
    utterance.lang = localeMap[langCode] || "en-US";
    utterance.rate = 0.95; // Slightly slower for clear rural kiosk comprehension

    utterance.onend = () => {
        setListenButtonState(false);
    };
    utterance.onerror = (e) => {
        console.error("Browser speech error:", e);
        setListenButtonState(false);
    };

    window.speechSynthesis.speak(utterance);
}

function stopAudioPlayback() {
    if (currentAudio) {
        currentAudio.pause();
        currentAudio.currentTime = 0;
        currentAudio = null;
    }
    if ('speechSynthesis' in window) {
        window.speechSynthesis.cancel();
    }
    setListenButtonState(false);
}

function setListenButtonState(playing) {
    isAudioPlaying = playing;
    const btn = document.getElementById("btnListenScreen");
    const icon = document.getElementById("listenIcon");
    const label = document.getElementById("listenLabel");

    if (!btn) return;

    if (playing) {
        btn.classList.add("playing");
        if (icon) icon.innerText = "⏹️";
        if (label) label.innerText = "Stop Audio";
    } else {
        btn.classList.remove("playing");
        if (icon) icon.innerText = "🔊";
        if (label) label.innerText = defaultListenLabel;
    }
}

async function playTTS(text, langCode = "en") {
    const cleanText = (text || "").trim();
    if (!cleanText) return;

    if (isAudioPlaying) {
        stopAudioPlayback();
        return;
    }

    setListenButtonState(true);
    try {
        const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute("content") || "";
        const res = await fetch("/api/speech/tts", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-CSRF-Token": csrfToken
            },
            body: JSON.stringify({ text: cleanText, language: langCode, voice: "alloy" })
        });
        if (res.ok) {
            const blob = await res.blob();
            const audioUrl = URL.createObjectURL(blob);
            currentAudio = new Audio(audioUrl);
            currentAudio.onended = () => {
                setListenButtonState(false);
                currentAudio = null;
            };
            currentAudio.onerror = () => fallbackToBrowserSpeech(cleanText, langCode);
            await currentAudio.play();
            return;
        }
    } catch (err) {
        console.warn("Server TTS unavailable, falling back to browser SpeechSynthesis:", err);
    }
    fallbackToBrowserSpeech(cleanText, langCode);
}
