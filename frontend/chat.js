const storageKeys = {
  token: "atoz_token",
  firstName: "atoz_first_name",
  customerId: "atoz_customer_id",
};

let conversationHistory = [];

const loginScreen = document.getElementById("login-screen");
const chatScreen = document.getElementById("chat-screen");
const loginForm = document.getElementById("login-form");
const chatForm = document.getElementById("chat-form");
const loginError = document.getElementById("login-error");
const greeting = document.getElementById("greeting");
const messages = document.getElementById("messages");
const messageInput = document.getElementById("message-input");
const logoutButton = document.getElementById("logout-button");

function getToken() {
  return localStorage.getItem(storageKeys.token);
}

function getFirstName() {
  return localStorage.getItem(storageKeys.firstName) || "there";
}

function decodeTokenPayload(token) {
  const payload = token.split(".")[1];
  const normalized = payload.replace(/-/g, "+").replace(/_/g, "/");
  const padded = normalized.padEnd(Math.ceil(normalized.length / 4) * 4, "=");
  return JSON.parse(atob(padded));
}

function showLogin() {
  loginScreen.classList.remove("hidden");
  chatScreen.classList.add("hidden");
  chatScreen.setAttribute("aria-hidden", "true");
  loginScreen.setAttribute("aria-hidden", "false");
  loginError.textContent = "";
}

function showChat() {
  loginScreen.classList.add("hidden");
  chatScreen.classList.remove("hidden");
  loginScreen.setAttribute("aria-hidden", "true");
  chatScreen.setAttribute("aria-hidden", "false");
  greeting.textContent = `Hi, ${getFirstName()}`;
  if (!messages.children.length) {
    appendBotMessage(`Hi ${getFirstName()}! How can I help you today?`, []);
  }
  window.setTimeout(() => messageInput.focus(), 100);
}

function persistSession(data) {
  localStorage.setItem(storageKeys.token, data.token);
  localStorage.setItem(storageKeys.firstName, data.first_name);
  localStorage.setItem(storageKeys.customerId, data.customer_id);
}

function clearSession() {
  Object.values(storageKeys).forEach((key) => localStorage.removeItem(key));
}

function isTokenExpired(token) {
  try {
    const payload = decodeTokenPayload(token);
    return payload.exp * 1000 <= Date.now();
  } catch (error) {
    return true;
  }
}

function stripMarkdown(text) {
  return text
    .replace(/\*\*(.*?)\*\*/g, "$1")
    .replace(/\*(.*?)\*/g, "$1")
    .replace(/^#{1,6}\s+/gm, "")
    .replace(/\|[^\n]+\|/g, "")
    .replace(/^\s*[-*]\s+/gm, "• ")
    .replace(/-{3,}/g, "")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

function appendMessage(role, text, sources = []) {
  const row = document.createElement("div");
  row.className = `message-row ${role}`;

  const bubble = document.createElement("div");
  bubble.className = "message-bubble";
  bubble.textContent = stripMarkdown(text);

  if (sources.length && role === "bot") {
    const meta = document.createElement("div");
    meta.className = "message-meta";
    meta.textContent = `Source: ${sources.map((source) => source.split("/").pop()).join(", ")}`;
    bubble.appendChild(meta);
  }

  row.appendChild(bubble);
  messages.appendChild(row);
  messages.scrollTop = messages.scrollHeight;
}

function appendUserMessage(text) {
  appendMessage("user", text);
}

function appendBotMessage(text, sources) {
  appendMessage("bot", text, sources);
}

function appendTypingIndicator() {
  const row = document.createElement("div");
  row.className = "message-row bot";
  row.id = "typing-row";

  const bubble = document.createElement("div");
  bubble.className = "message-bubble";
  bubble.innerHTML = `<div class="typing-indicator"><span></span><span></span><span></span></div>`;

  row.appendChild(bubble);
  messages.appendChild(row);
  messages.scrollTop = messages.scrollHeight;
}

function removeTypingIndicator() {
  document.getElementById("typing-row")?.remove();
}

async function login(email, password) {
  const response = await fetch("/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });

  if (!response.ok) {
    throw new Error("Invalid email or password.");
  }

  const data = await response.json();
  conversationHistory = [];
  persistSession(data);
  showChat();
}

async function sendMessage(text) {
  const token = getToken();
  if (!token) {
    throw new Error("Session expired, please log in again.");
  }

  const response = await fetch("/chat", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ message: text, history: conversationHistory }),
  });

  if (response.status === 401) {
    clearSession();
    conversationHistory = [];
    showLogin();
    throw new Error("Session expired, please log in again.");
  }

  if (response.status === 400) {
    const payload = await response.json();
    throw new Error(payload.detail || "Your message was blocked.");
  }

  if (!response.ok) {
    throw new Error("The assistant is unavailable right now.");
  }

  return response.json();
}

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  loginError.textContent = "";
  const email = document.getElementById("email").value.trim();
  const password = document.getElementById("password").value;

  try {
    await login(email, password);
  } catch (error) {
    loginError.textContent = error.message;
  }
});

chatForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const text = messageInput.value.trim();
  if (!text) {
    return;
  }

  messageInput.value = "";
  appendUserMessage(text);
  appendTypingIndicator();

  try {
    const payload = await sendMessage(text);
    removeTypingIndicator();
    appendBotMessage(payload.response, payload.sources || []);
    if (payload.history) {
      conversationHistory = payload.history;
    }
  } catch (error) {
    removeTypingIndicator();
    appendBotMessage(error.message, []);
  }
});

logoutButton.addEventListener("click", () => {
  clearSession();
  conversationHistory = [];
  messages.innerHTML = "";
  showLogin();
});

window.addEventListener("load", () => {
  const token = getToken();
  if (token && !isTokenExpired(token)) {
    showChat();
  } else {
    clearSession();
    showLogin();
  }
});
