const API_BASE = window.location.hostname === 'localhost' ? 'http://localhost:8000/api' : '/api';

// DOM Elements
const authSection = document.getElementById('auth-section');
const dashboard = document.getElementById('dashboard');
const emailInput = document.getElementById('email');
const passwordInput = document.getElementById('password');
const btnLogin = document.getElementById('btn-login');
const btnRegister = document.getElementById('btn-register');
const authMessage = document.getElementById('auth-message');
const userEmailDisplay = document.getElementById('user-email');
const btnLogout = document.getElementById('btn-logout');

const taskForm = document.getElementById('task-form');
const taskInput = document.getElementById('new-task-title');
const taskList = document.getElementById('task-list');

const chatForm = document.getElementById('chat-form');
const chatInput = document.getElementById('chat-input');
const chatWindow = document.getElementById('chat-window');

// State
let token = localStorage.getItem('token');
let user = null;
let savedApiKey = localStorage.getItem('gemini_api_key') || '';

// Settings Elements
const btnSettings = document.getElementById('btn-settings');
const settingsModal = document.getElementById('settings-modal');
const apiKeyInput = document.getElementById('api-key-input');
const btnSaveSettings = document.getElementById('btn-save-settings');

btnSettings.addEventListener('click', () => {
    settingsModal.classList.remove('hidden');
    apiKeyInput.value = savedApiKey;
});

btnSaveSettings.addEventListener('click', () => {
    savedApiKey = apiKeyInput.value.trim();
    localStorage.setItem('gemini_api_key', savedApiKey);
    settingsModal.classList.add('hidden');
});

// Initialize
function init() {
    if (token) {
        fetchUser();
    }
}

// Authentication
async function fetchUser() {
    try {
        const res = await fetch(`${API_BASE}/users/me`, {
            headers: { 'Authorization': `Bearer ${token}` }
        });
        if (res.ok) {
            user = await res.json();
            showDashboard();
            fetchTasks();
        } else {
            logout();
        }
    } catch (e) {
        console.error('Failed to fetch user', e);
    }
}

async function login() {
    const formData = new URLSearchParams();
    formData.append('username', emailInput.value);
    formData.append('password', passwordInput.value);
    
    try {
        const res = await fetch(`${API_BASE}/auth/token`, {
            method: 'POST',
            body: formData,
        });
        const data = await res.json();
        if (res.ok) {
            token = data.access_token;
            localStorage.setItem('token', token);
            authMessage.classList.add('hidden');
            fetchUser();
        } else {
            showError(data.detail || 'Login failed');
        }
    } catch (e) {
        showError('Network error');
    }
}

async function register() {
    try {
        const res = await fetch(`${API_BASE}/auth/register`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ email: emailInput.value, password: passwordInput.value })
        });
        const data = await res.json();
        if (res.ok) {
            login();
        } else {
            showError(data.detail || 'Registration failed');
        }
    } catch (e) {
        showError('Network error');
    }
}

function logout() {
    token = null;
    user = null;
    localStorage.removeItem('token');
    showAuth();
}

// Tasks
async function fetchTasks() {
    try {
        const res = await fetch(`${API_BASE}/tasks/`, {
            headers: { 'Authorization': `Bearer ${token}` }
        });
        if (res.ok) {
            const tasks = await res.json();
            renderTasks(tasks);
        }
    } catch (e) {
        console.error('Failed to fetch tasks', e);
    }
}

async function addTask(title) {
    try {
        const res = await fetch(`${API_BASE}/tasks/`, {
            method: 'POST',
            headers: { 
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${token}` 
            },
            body: JSON.stringify({ title, completed: false })
        });
        if (res.ok) {
            fetchTasks();
            taskInput.value = '';
        }
    } catch (e) {
        console.error('Failed to add task', e);
    }
}

async function updateTaskStatus(taskId, completed) {
    try {
        await fetch(`${API_BASE}/tasks/${taskId}?completed=${completed}`, {
            method: 'PUT',
            headers: { 'Authorization': `Bearer ${token}` }
        });
        fetchTasks();
    } catch (e) {
        console.error('Failed to update task', e);
    }
}

async function deleteTask(taskId) {
    try {
        await fetch(`${API_BASE}/tasks/${taskId}`, {
            method: 'DELETE',
            headers: { 'Authorization': `Bearer ${token}` }
        });
        fetchTasks();
    } catch (e) {
        console.error('Failed to delete task', e);
    }
}

function renderTasks(tasks) {
    taskList.innerHTML = '';
    tasks.forEach(task => {
        const li = document.createElement('li');
        li.innerHTML = `
            <span style="${task.completed ? 'text-decoration: line-through; opacity: 0.6;' : ''}">${task.title}</span>
            <div>
                <input type="checkbox" ${task.completed ? 'checked' : ''} aria-label="Mark task done" style="width: auto; margin-right: 0.5rem;" onchange="updateTaskStatus(${task.id}, this.checked)">
                <button onclick="deleteTask(${task.id})" class="btn text-btn small" aria-label="Delete Task" style="color: #ef4444; padding:0; min-width:auto;">✕</button>
            </div>
        `;
        taskList.appendChild(li);
    });
}

// Chat
async function sendChat(message) {
    appendMessage(message, 'user-message');
    chatInput.value = '';
    
    // Auto-scroll logic happens in appendMessage
    
    try {
        const res = await fetch(`${API_BASE}/ai/chat`, {
            method: 'POST',
            headers: { 
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${token}`,
                'x-gemini-key': savedApiKey
            },
            body: JSON.stringify({ message })
        });
        const data = await res.json();
        if (res.ok) {
            appendMessage(data.response, 'ai-message');
        } else {
            appendMessage('Error processing request.', 'ai-message error');
        }
    } catch (e) {
        appendMessage('Network error communicating with AI.', 'ai-message error');
    }
}

function appendMessage(text, className) {
    const msgDiv = document.createElement('div');
    msgDiv.className = `message ${className}`;
    msgDiv.textContent = text;
    chatWindow.appendChild(msgDiv);
    chatWindow.scrollTop = chatWindow.scrollHeight;
}

// UI Helpers
function showDashboard() {
    authSection.classList.add('hidden');
    dashboard.classList.remove('hidden');
    userEmailDisplay.textContent = user.email;
}

function showAuth() {
    authSection.classList.remove('hidden');
    dashboard.classList.add('hidden');
    emailInput.value = '';
    passwordInput.value = '';
}

function showError(msg) {
    authMessage.textContent = msg;
    authMessage.classList.remove('hidden');
}

// Event Listeners
btnLogin.addEventListener('click', login);
btnRegister.addEventListener('click', register);
btnLogout.addEventListener('click', logout);

taskForm.addEventListener('submit', (e) => {
    e.preventDefault();
    if (taskInput.value.trim()) addTask(taskInput.value.trim());
});

chatForm.addEventListener('submit', (e) => {
    e.preventDefault();
    if (chatInput.value.trim()) sendChat(chatInput.value.trim());
});

// Cloud Upload Logic
const noteUpload = document.getElementById('note-upload');
const btnUpload = document.getElementById('btn-upload');

noteUpload.addEventListener('change', () => {
    if (noteUpload.files.length > 0) {
        btnUpload.removeAttribute('disabled');
        btnUpload.textContent = `Upload ${noteUpload.files[0].name}`;
    } else {
        btnUpload.setAttribute('disabled', 'true');
        btnUpload.textContent = 'Upload to GCS';
    }
});

btnUpload.addEventListener('click', async () => {
    if (noteUpload.files.length === 0) return;
    const file = noteUpload.files[0];
    const formData = new FormData();
    formData.append('file', file);
    
    btnUpload.textContent = 'Uploading...';
    btnUpload.setAttribute('disabled', 'true');
    
    try {
        const res = await fetch(`${API_BASE}/notes/upload`, {
            method: 'POST',
            headers: {
                'Authorization': `Bearer ${token}`,
                'x-gemini-key': savedApiKey
            },
            body: formData
        });
        const data = await res.json();
        
        if (res.ok) {
            appendMessage(`Uploaded! \nGCS Status: ${data.message}\nAI Summary: ${data.summary}`, 'ai-message');
        } else {
            appendMessage(`Upload failed: ${data.detail || 'Unknown error'}`, 'error');
        }
    } catch (e) {
        console.error('File upload failed', e);
        appendMessage('Network error during upload', 'error');
    } finally {
        btnUpload.textContent = 'Upload to GCS';
        noteUpload.value = '';
    }
});

// Run Init
init();
