/**
 * hr411.ai — Chat UI
 * Port of uncs.ai app.js adapted for HR domain.
 */

// ── State ──────────────────────────────────────────────────────────
let authToken = null;
let currentUser = null;
let currentConvId = null;
let conversations = [];
let isStreaming = false;

// ── MSAL Config ────────────────────────────────────────────────────
let msalInstance = null;

function initMSAL(clientId, tenantId) {
    if (!clientId) return;
    msalInstance = new msal.PublicClientApplication({
        auth: {
            clientId: clientId,
            authority: `https://login.microsoftonline.com/${tenantId || 'common'}`,
            redirectUri: window.location.origin,
        },
        cache: { cacheLocation: 'sessionStorage' },
    });
}

// ── Auth ────────────────────────────────────────────────────────────

async function loginMicrosoft() {
    if (!msalInstance) {
        showLoginError('Microsoft SSO is not configured.');
        return;
    }
    try {
        const result = await msalInstance.loginPopup({ scopes: ['openid', 'profile', 'email'] });
        await authenticateWithServer(result.idToken, 'azure_ad');
    } catch (err) {
        console.error('Microsoft login failed:', err);
        showLoginError('Microsoft login failed. Please try again.');
    }
}

async function loginGoogle() {
    showLoginError('Google Sign-In: Use the Google button when it loads.');
}

function handleGoogleCallback(response) {
    authenticateWithServer(response.credential, 'google');
}

async function authenticateWithServer(idToken, provider) {
    try {
        const resp = await fetch('/api/login', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ token: idToken, provider }),
        });

        if (!resp.ok) {
            const err = await resp.json();
            showLoginError(err.detail || 'Login failed');
            return;
        }

        const data = await resp.json();
        authToken = data.token;
        currentUser = {
            email: data.user_email,
            name: data.user_name,
            tenantId: data.tenant_id,
            tenantName: data.tenant_name,
            role: data.role,
            accessLevel: data.access_level,
        };

        sessionStorage.setItem('hr411_token', authToken);
        sessionStorage.setItem('hr411_user', JSON.stringify(currentUser));

        showApp();
    } catch (err) {
        console.error('Auth error:', err);
        showLoginError('Authentication failed. Please try again.');
    }
}

async function logout() {
    try {
        await fetch('/api/logout', {
            method: 'POST',
            headers: { 'Authorization': `Bearer ${authToken}` },
        });
    } catch (_) {}
    authToken = null;
    currentUser = null;
    sessionStorage.removeItem('hr411_token');
    sessionStorage.removeItem('hr411_user');
    showLogin();
}

async function checkSession() {
    const token = sessionStorage.getItem('hr411_token');
    const user = sessionStorage.getItem('hr411_user');
    if (!token || !user) return false;

    try {
        const resp = await fetch('/api/session', {
            headers: { 'Authorization': `Bearer ${token}` },
        });
        if (resp.ok) {
            authToken = token;
            currentUser = JSON.parse(user);
            return true;
        }
    } catch (_) {}
    return false;
}

// ── UI State ───────────────────────────────────────────────────────

function showLogin() {
    document.getElementById('login-overlay').style.display = 'flex';
    document.getElementById('app').style.display = 'none';
}

function showApp() {
    document.getElementById('login-overlay').style.display = 'none';
    document.getElementById('app').style.display = 'flex';
    document.getElementById('user-name').textContent = currentUser.name;
    document.getElementById('user-role').textContent = currentUser.role;
    loadConversations();
}

function showLoginError(msg) {
    const el = document.getElementById('login-error');
    el.textContent = msg;
    el.style.display = 'block';
}

// ── Conversations ──────────────────────────────────────────────────

async function loadConversations() {
    try {
        const resp = await fetch('/api/conversations', {
            headers: { 'Authorization': `Bearer ${authToken}` },
        });
        if (resp.ok) {
            const data = await resp.json();
            conversations = data.conversations || [];
            renderConversationList();
        }
    } catch (err) {
        console.error('Failed to load conversations:', err);
    }
}

function renderConversationList() {
    const list = document.getElementById('conversation-list');
    if (!conversations.length) {
        list.innerHTML = '<p class="empty-state">No conversations yet</p>';
        return;
    }

    list.innerHTML = conversations.map(c => `
        <div class="conversation-item ${c.id === currentConvId ? 'active' : ''}"
             onclick="loadConversation('${c.id}')">
            <span class="conv-title">${escapeHtml(c.title)}</span>
            <span class="conv-date">${formatDate(c.updated_at)}</span>
        </div>
    `).join('');
}

async function loadConversation(convId) {
    currentConvId = convId;
    renderConversationList();

    try {
        const resp = await fetch(`/api/conversations/${convId}`, {
            headers: { 'Authorization': `Bearer ${authToken}` },
        });
        if (resp.ok) {
            const conv = await resp.json();
            document.getElementById('chat-title').textContent = conv.title;
            renderMessages(conv.messages || []);
        }
    } catch (err) {
        console.error('Failed to load conversation:', err);
    }
}

function newConversation() {
    currentConvId = null;
    document.getElementById('chat-title').textContent = 'New conversation';
    document.getElementById('messages').innerHTML = `
        <div class="welcome-message">
            <h2>Welcome to HR<span class="accent">411</span>.ai</h2>
            <p>Ask me anything about employment law, company policies, or leave management.</p>
            <div class="suggestion-cards">
                <button class="suggestion-card" onclick="sendSuggestion(this)">What employment laws apply to my company?</button>
                <button class="suggestion-card" onclick="sendSuggestion(this)">Generate an anti-harassment policy for my state</button>
                <button class="suggestion-card" onclick="sendSuggestion(this)">What are the FMLA eligibility requirements?</button>
                <button class="suggestion-card" onclick="sendSuggestion(this)">What policies should be in our employee handbook?</button>
            </div>
        </div>
    `;
    renderConversationList();
}

// ── Messages ───────────────────────────────────────────────────────

function renderMessages(messages) {
    const container = document.getElementById('messages');
    container.innerHTML = messages.map(m => createMessageBubble(m.role, m.content, m.agent_used)).join('');
    scrollToBottom();
}

function createMessageBubble(role, content, agentUsed) {
    const isUser = role === 'user';
    const agentLabel = agentUsed ? `<span class="agent-label">${agentUsed} agent</span>` : '';

    return `
        <div class="message ${isUser ? 'message-user' : 'message-assistant'}">
            <div class="message-content">
                ${agentLabel}
                ${isUser ? escapeHtml(content) : marked.parse(content)}
            </div>
        </div>
    `;
}

function appendMessage(role, content, agentUsed) {
    const container = document.getElementById('messages');
    // Remove welcome message if present
    const welcome = container.querySelector('.welcome-message');
    if (welcome) welcome.remove();

    container.insertAdjacentHTML('beforeend', createMessageBubble(role, content, agentUsed));
    scrollToBottom();
}

function scrollToBottom() {
    const container = document.getElementById('messages');
    container.scrollTop = container.scrollHeight;
}

// ── Sending Messages ───────────────────────────────────────────────

function sendSuggestion(btn) {
    const text = btn.textContent.trim();
    document.getElementById('message-input').value = text;
    sendMessage();
}

async function sendMessage() {
    const input = document.getElementById('message-input');
    const text = input.value.trim();
    if (!text || isStreaming) return;

    isStreaming = true;
    input.value = '';
    autoResize(input);
    updateSendButton();

    // Show user message
    appendMessage('user', text);

    // Create streaming assistant bubble
    const container = document.getElementById('messages');
    const assistantDiv = document.createElement('div');
    assistantDiv.className = 'message message-assistant';
    assistantDiv.innerHTML = `
        <div class="message-content">
            <div class="streaming-indicator">
                <span class="dot"></span><span class="dot"></span><span class="dot"></span>
            </div>
        </div>
    `;
    container.appendChild(assistantDiv);
    scrollToBottom();

    const contentDiv = assistantDiv.querySelector('.message-content');

    try {
        const resp = await fetch('/api/chat/stream', {
            method: 'POST',
            headers: {
                'Authorization': `Bearer ${authToken}`,
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                message: text,
                conversation_id: currentConvId,
            }),
        });

        const reader = resp.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';

        while (true) {
            const { done, value } = await reader.read();
            if (done) break;

            buffer += decoder.decode(value, { stream: true });
            const lines = buffer.split('\n');
            buffer = lines.pop(); // Keep incomplete line

            for (const line of lines) {
                if (!line.startsWith('data: ')) continue;
                try {
                    const data = JSON.parse(line.slice(6));
                    handleSSEEvent(data, contentDiv);
                } catch (_) {}
            }
        }
    } catch (err) {
        console.error('Stream error:', err);
        contentDiv.innerHTML = '<p class="error">Connection error. Please try again.</p>';
    }

    isStreaming = false;
    updateSendButton();
}

function handleSSEEvent(data, contentDiv) {
    switch (data.type) {
        case 'status':
            contentDiv.innerHTML = `<div class="status-indicator">${escapeHtml(data.message)}</div>`;
            break;

        case 'agent':
            const badge = document.getElementById('agent-badge');
            badge.textContent = `${data.name} agent`;
            badge.style.display = 'inline-block';
            badge.className = `agent-badge agent-${data.name}`;
            break;

        case 'tool_call':
            contentDiv.innerHTML = `
                <div class="tool-indicator">
                    <span class="tool-icon">&#128269;</span>
                    Using <strong>${escapeHtml(data.tool)}</strong>...
                </div>
            `;
            break;

        case 'tool_result':
            // Keep showing, will be replaced by next event
            break;

        case 'text_delta':
            contentDiv.innerHTML = marked.parse(data.content);
            scrollToBottom();
            break;

        case 'done':
            if (data.answer) {
                contentDiv.innerHTML = marked.parse(data.answer);
                if (data.sources && data.sources.length) {
                    contentDiv.innerHTML += `
                        <div class="sources">
                            Sources: ${data.sources.map(s => escapeHtml(s)).join(', ')}
                        </div>
                    `;
                }
            }
            document.getElementById('agent-badge').style.display = 'none';
            scrollToBottom();
            break;

        case 'message_saved':
            if (data.conversation_id) {
                currentConvId = data.conversation_id;
                loadConversations();
            }
            break;

        case 'error':
            contentDiv.innerHTML = `<p class="error">${escapeHtml(data.message)}</p>`;
            break;
    }
}

// ── Input Handling ─────────────────────────────────────────────────

function handleKeyDown(e) {
    if (e.key === 'Enter' && e.ctrlKey) {
        e.preventDefault();
        sendMessage();
    }
}

function autoResize(el) {
    el.style.height = 'auto';
    el.style.height = Math.min(el.scrollHeight, 200) + 'px';
    updateSendButton();
}

function updateSendButton() {
    const btn = document.getElementById('btn-send');
    const input = document.getElementById('message-input');
    btn.disabled = !input.value.trim() || isStreaming;
}

// ── Sidebar ────────────────────────────────────────────────────────

function toggleSidebar() {
    document.getElementById('sidebar').classList.toggle('open');
}

// ── Utilities ──────────────────────────────────────────────────────

function escapeHtml(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
}

function formatDate(isoStr) {
    if (!isoStr) return '';
    const d = new Date(isoStr);
    const now = new Date();
    const diff = now - d;

    if (diff < 86400000) { // Today
        return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    }
    if (diff < 172800000) return 'Yesterday';
    return d.toLocaleDateString([], { month: 'short', day: 'numeric' });
}

// ── Init ───────────────────────────────────────────────────────────

(async function init() {
    // Try to restore session
    if (await checkSession()) {
        showApp();
    } else {
        showLogin();
    }

    // Initialize MSAL (config will come from server in production)
    // For now, check if Azure env vars are set
    try {
        const resp = await fetch('/api/health');
        if (resp.ok) {
            // Server is running — MSAL init would need client ID
            // This will be injected by the server in production
        }
    } catch (_) {}

    // Auto-resize input
    const input = document.getElementById('message-input');
    if (input) {
        input.addEventListener('input', () => updateSendButton());
    }
})();
