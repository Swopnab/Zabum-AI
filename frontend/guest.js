const form = document.getElementById('composer');
const prompt = document.getElementById('prompt');
const messages = document.getElementById('messages');
const thread = document.getElementById('thread');
const feedback = document.getElementById('feedback');
const welcome = document.getElementById('welcome');
const send = document.getElementById('send');
const newChat = document.getElementById('newChat');
let history = [];

function makeMessage(role, content) {
    const row = document.createElement('article');
    row.className = 'message-row ' + role;
    row.setAttribute('aria-label', role === 'user' ? 'You' : 'Zabum');
    const wrapper = document.createElement('div');
    wrapper.className = 'message-content-wrapper';
    const bubble = document.createElement('div');
    bubble.className = 'message-bubble';
    bubble.textContent = content;
    wrapper.append(bubble);
    row.append(wrapper);
    messages.append(row);
    thread.scrollTop = thread.scrollHeight;
    return row;
}

form.addEventListener('submit', async event => {
    event.preventDefault();
    const content = prompt.value.trim();
    if (!content || send.disabled) return;
    const turn = { role: 'user', content };
    send.disabled = newChat.disabled = true;
    prompt.value = '';
    welcome.hidden = true;
    const row = makeMessage('user', content);
    feedback.textContent = 'Zabum is thinking…';
    try {
        const response = await fetch('/api/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ messages: [...history, turn] }),
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || 'Could not send the message.');
        makeMessage('assistant', data.reply);
        history = [...history, turn, { role: 'assistant', content: data.reply.slice(0, 3000) }].slice(-8);
        feedback.textContent = '';
    } catch (error) {
        row.remove();
        welcome.hidden = history.length > 0;
        if (!prompt.value) prompt.value = content;
        feedback.textContent = error.message;
    } finally {
        send.disabled = newChat.disabled = false;
        prompt.focus();
    }
});

prompt.addEventListener('keydown', event => {
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
        event.preventDefault();
        form.requestSubmit();
    }
});

newChat.addEventListener('click', () => {
    history = [];
    messages.replaceChildren();
    welcome.hidden = false;
    feedback.textContent = prompt.value = '';
    prompt.focus();
});
