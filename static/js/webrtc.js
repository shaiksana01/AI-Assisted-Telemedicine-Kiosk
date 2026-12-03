// WebRTC Video Call Implementation for AI-Assisted Telemedicine Kiosk
// Supports peer-to-peer audio/video consultations between Doctor & Patient

let localStream = null;
let peerConnection = null;
let isAudioMuted = false;
let isVideoOff = false;
let signalingPollInterval = null;
let icePollInterval = null;
let candidateCache = new Set();
let pendingIceCandidates = [];

let rtcConfig = {
    iceServers: [
        { urls: "stun:stun.l.google.com:19302" },
        { urls: "stun:stun1.l.google.com:19302" }
    ]
};

// Load dynamic STUN/TURN config from backend
async function loadRTCConfig() {
    try {
        const res = await fetch("/api/webrtc/config");
        if (res.ok) {
            const data = await res.json();
            if (data.iceServers && data.iceServers.length > 0) {
                rtcConfig.iceServers = data.iceServers;
            }
        }
    } catch (e) {
        console.warn("Using fallback STUN servers:", e);
    }
}

async function initWebRTC(roomId, userRole, userName) {
    const localVideo = document.getElementById("localVideo");
    const statusText = document.getElementById("callStatusText");

    await loadRTCConfig();

    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        if (statusText) {
            statusText.innerText = "MediaDevices API requires HTTPS or localhost.";
            statusText.style.color = "#f59e0b";
        }
        return;
    }

    try {
        try {
            localStream = await navigator.mediaDevices.getUserMedia({ video: true, audio: true });
        } catch (camErr) {
            // Fallback to audio-only if camera is unavailable
            localStream = await navigator.mediaDevices.getUserMedia({ video: false, audio: true });
        }
        if (localVideo) localVideo.srcObject = localStream;
        if (statusText) statusText.innerText = "Camera & Microphone Ready";

        await fetch(`/api/webrtc/room/${roomId}/join`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ role: userRole, user_id: userName })
        });
    } catch (e) {
        console.error("Camera/Mic access error:", e);
        if (statusText) {
            statusText.innerText = "Camera or microphone permission required. Please grant permission in browser.";
            statusText.style.color = "#ef4444";
        }
    }
}

async function flushPendingIceCandidates() {
    if (!peerConnection || !peerConnection.remoteDescription) return;
    while (pendingIceCandidates.length > 0) {
        const candidate = pendingIceCandidates.shift();
        try {
            await peerConnection.addIceCandidate(new RTCIceCandidate(candidate));
        } catch (err) {
            console.warn("Skipping invalid ICE candidate:", err);
        }
    }
}

function pollIceCandidates(roomId, userRole) {
    if (icePollInterval) clearInterval(icePollInterval);
    icePollInterval = setInterval(async () => {
        if (!peerConnection) return;
        try {
            const res = await fetch(`/api/webrtc/room/${roomId}/ice-candidates?role=${userRole}`);
            const data = await res.json();
            if (data.success && data.candidates) {
                for (const c of data.candidates) {
                    const cKey = JSON.stringify(c);
                    if (!candidateCache.has(cKey)) {
                        candidateCache.add(cKey);
                        if (peerConnection.remoteDescription) {
                            await peerConnection.addIceCandidate(new RTCIceCandidate(c));
                        } else {
                            pendingIceCandidates.push(c);
                        }
                    }
                }
            }
        } catch (err) {
            // silent retry
        }
    }, 1500);
}

async function startPeerCall(roomId, userRole) {
    const statusText = document.getElementById("callStatusText");
    const remotePlaceholder = document.getElementById("remotePlaceholder");
    const remoteVideo = document.getElementById("remoteVideo");

    if (!localStream) {
        if (statusText) statusText.innerText = "Accessing camera & microphone...";
        await initWebRTC(roomId, userRole, userRole);
    }

    try {
        await loadRTCConfig();
        if (peerConnection) {
            peerConnection.close();
        }
        peerConnection = new RTCPeerConnection(rtcConfig);
        candidateCache.clear();
        pendingIceCandidates = [];

        if (localStream) {
            localStream.getTracks().forEach(track => {
                peerConnection.addTrack(track, localStream);
            });
        }

        peerConnection.ontrack = (event) => {
            if (remoteVideo) {
                remoteVideo.srcObject = event.streams[0];
                if (remotePlaceholder) remotePlaceholder.style.display = "none";
            }
            if (statusText) {
                statusText.innerText = "Live Encrypted P2P Consultation Active ✅";
                statusText.style.color = "#4ade80";
            }
        };

        peerConnection.onicecandidate = async (event) => {
            if (event.candidate) {
                await fetch(`/api/webrtc/room/${roomId}/ice-candidate`, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ role: userRole, candidate: event.candidate })
                });
            }
        };

        peerConnection.onconnectionstatechange = () => {
            if (!peerConnection) return;
            const state = peerConnection.connectionState;
            if (statusText) {
                if (state === "connected") {
                    statusText.innerText = "Live Encrypted P2P Consultation Active ✅";
                    statusText.style.color = "#4ade80";
                } else if (state === "disconnected" || state === "failed") {
                    statusText.innerText = "Peer disconnected. You can retry call.";
                    statusText.style.color = "#f59e0b";
                } else if (state === "connecting") {
                    statusText.innerText = "Connecting live media stream...";
                }
            }
        };

        pollIceCandidates(roomId, userRole);

        if (userRole === "doctor") {
            const offer = await peerConnection.createOffer();
            await peerConnection.setLocalDescription(offer);
            await fetch(`/api/webrtc/room/${roomId}/offer`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ offer: offer })
            });

            if (statusText) statusText.innerText = "Calling patient kiosk... Waiting for patient to join.";

            // Poll for patient's answer
            if (signalingPollInterval) clearInterval(signalingPollInterval);
            signalingPollInterval = setInterval(async () => {
                try {
                    const res = await fetch(`/api/webrtc/room/${roomId}/answer`);
                    const data = await res.json();
                    if (data.success && data.answer) {
                        clearInterval(signalingPollInterval);
                        await peerConnection.setRemoteDescription(new RTCSessionDescription(data.answer));
                        await flushPendingIceCandidates();
                        if (statusText) statusText.innerText = "Live Encrypted P2P Consultation Active ✅";
                    }
                } catch (e) {}
            }, 1500);

        } else {
            // Patient polling for doctor's offer
            if (statusText) statusText.innerText = "Waiting for doctor to initiate call...";
            if (signalingPollInterval) clearInterval(signalingPollInterval);

            signalingPollInterval = setInterval(async () => {
                try {
                    const res = await fetch(`/api/webrtc/room/${roomId}/offer`);
                    const data = await res.json();
                    if (data.success && data.offer) {
                        clearInterval(signalingPollInterval);
                        await peerConnection.setRemoteDescription(new RTCSessionDescription(data.offer));
                        await flushPendingIceCandidates();
                        const answer = await peerConnection.createAnswer();
                        await peerConnection.setLocalDescription(answer);
                        await fetch(`/api/webrtc/room/${roomId}/answer`, {
                            method: "POST",
                            headers: { "Content-Type": "application/json" },
                            body: JSON.stringify({ answer: answer })
                        });
                        if (statusText) statusText.innerText = "Connecting with attending physician...";
                    }
                } catch (e) {}
            }, 1500);
        }

    } catch (err) {
        console.error("WebRTC error:", err);
        if (statusText) {
            statusText.innerText = "Unable to connect call: " + err.message;
            statusText.style.color = "#ef4444";
        }
    }
}

function toggleMuteAudio() {
    if (localStream) {
        const audioTracks = localStream.getAudioTracks();
        if (audioTracks.length > 0) {
            isAudioMuted = !isAudioMuted;
            audioTracks[0].enabled = !isAudioMuted;
            const btn = document.getElementById("btnMuteAudio");
            if (btn) btn.innerText = isAudioMuted ? "🔇 Unmute" : "🎙️ Mute";
        }
    }
}

function toggleMuteVideo() {
    if (localStream) {
        const videoTracks = localStream.getVideoTracks();
        if (videoTracks.length > 0) {
            isVideoOff = !isVideoOff;
            videoTracks[0].enabled = !isVideoOff;
            const btn = document.getElementById("btnMuteVideo");
            if (btn) btn.innerText = isVideoOff ? "📹 Video On" : "📹 Video Off";
        }
    }
}

function endCall(roomId, userRole) {
    if (signalingPollInterval) clearInterval(signalingPollInterval);
    if (icePollInterval) clearInterval(icePollInterval);

    if (peerConnection) {
        peerConnection.close();
        peerConnection = null;
    }
    if (localStream) {
        localStream.getTracks().forEach(track => track.stop());
        localStream = null;
    }

    const localVideo = document.getElementById("localVideo");
    const remoteVideo = document.getElementById("remoteVideo");
    const remotePlaceholder = document.getElementById("remotePlaceholder");
    const statusText = document.getElementById("callStatusText");

    if (localVideo) localVideo.srcObject = null;
    if (remoteVideo) remoteVideo.srcObject = null;
    if (remotePlaceholder) remotePlaceholder.style.display = "block";
    if (statusText) {
        statusText.innerText = "Call ended.";
        statusText.style.color = "#94a3b8";
    }

    fetch(`/api/webrtc/room/${roomId}/leave`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ role: userRole })
    }).catch(() => {});
}
