import React, { useEffect, useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Eye, EyeOff, KeyRound, Mail, Plus, Search, Shield, Trash2 } from 'lucide-react';
import './style.css';

const api = async (path, options = {}) => {
  const password = localStorage.getItem('account_manager_password') || '';
  const response = await fetch(path, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      'X-App-Password': password,
      ...(options.headers || {}),
    },
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: response.statusText }));
    throw new Error(error.detail || '请求失败');
  }
  return response.json();
};

function Login({ onLogin }) {
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');

  const submit = async (event) => {
    event.preventDefault();
    setError('');
    try {
      localStorage.setItem('account_manager_password', password);
      await api('/api/login', { method: 'POST', body: JSON.stringify({ password }) });
      onLogin();
    } catch (err) {
      localStorage.removeItem('account_manager_password');
      setError(err.message);
    }
  };

  return <main className="login-page">
    <form className="login-card" onSubmit={submit}>
      <div className="brand-mark"><Shield size={30} /></div>
      <h1>Account Manager</h1>
      <p>本地离线账户管理系统</p>
      <input autoFocus type="password" placeholder="输入访问密码" value={password} onChange={(e) => setPassword(e.target.value)} />
      {error && <div className="error">{error}</div>}
      <button type="submit">进入系统</button>
    </form>
  </main>;
}

function App() {
  const [authed, setAuthed] = useState(Boolean(localStorage.getItem('account_manager_password')));
  const [emails, setEmails] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [query, setQuery] = useState('');
  const [results, setResults] = useState([]);
  const [visiblePasswords, setVisiblePasswords] = useState({});
  const [newEmail, setNewEmail] = useState('');
  const [account, setAccount] = useState({ email_id: '', platform: '', username: '', password: '', totp_secret: '', recovery_email: '' });
  const [message, setMessage] = useState('');

  const selectedEmail = useMemo(() => emails.find((item) => item.id === selectedId), [emails, selectedId]);

  const loadTree = async () => {
    const data = await api('/api/data/tree');
    setEmails(data);
    if (!selectedId && data.length) setSelectedId(data[0].id);
  };

  useEffect(() => {
    if (authed) loadTree().catch(() => setAuthed(false));
  }, [authed]);

  useEffect(() => {
    if (!authed) return;
    const keyword = query.trim();
    if (!keyword) {
      setResults([]);
      return;
    }
    const timer = setTimeout(() => {
      api(`/api/search?q=${encodeURIComponent(keyword)}`).then(setResults).catch(() => setResults([]));
    }, 120);
    return () => clearTimeout(timer);
  }, [query, authed]);

  const addEmail = async (event) => {
    event.preventDefault();
    if (!newEmail.trim()) return;
    const created = await api('/api/emails', { method: 'POST', body: JSON.stringify({ email_address: newEmail.trim() }) });
    setNewEmail('');
    setSelectedId(created.id);
    await loadTree();
  };

  const saveAccount = async (event) => {
    event.preventDefault();
    const payload = { ...account, email_id: Number(account.email_id || selectedId) };
    await api('/api/accounts', { method: 'POST', body: JSON.stringify(payload) });
    setAccount({ email_id: '', platform: '', username: '', password: '', totp_secret: '', recovery_email: '' });
    setMessage('账号已保存');
    await loadTree();
    setTimeout(() => setMessage(''), 1800);
  };

  const removeAccount = async (id) => {
    if (!confirm('确认删除这个子账号？')) return;
    await api(`/api/accounts/${id}`, { method: 'DELETE' });
    await loadTree();
  };

  const removeEmail = async (id) => {
    if (!confirm('确认删除该邮箱及其所有绑定账号？')) return;
    await api(`/api/emails/${id}`, { method: 'DELETE' });
    setSelectedId(null);
    await loadTree();
  };

  if (!authed) return <Login onLogin={() => setAuthed(true)} />;

  const cards = query.trim() ? results : (selectedEmail?.accounts || []).map((item) => ({ ...item, email_address: selectedEmail.email_address }));

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="sidebar-header">
        <div><h2>Accounts</h2><span>{emails.length} 个邮箱</span></div>
        <button className="ghost" onClick={() => { localStorage.removeItem('account_manager_password'); setAuthed(false); }}>退出</button>
      </div>
      <label className="search-box"><Search size={18} /><input placeholder="搜索邮箱 / 平台 / 用户名" value={query} onChange={(e) => setQuery(e.target.value)} /></label>
      <form className="mini-form" onSubmit={addEmail}>
        <input placeholder="新增主邮箱" value={newEmail} onChange={(e) => setNewEmail(e.target.value)} />
        <button><Plus size={16} /></button>
      </form>
      <div className="email-list">
        {emails.map((email) => <button key={email.id} className={`email-item ${selectedId === email.id ? 'active' : ''}`} onClick={() => { setSelectedId(email.id); setQuery(''); }}>
          <Mail size={17} /><span>{email.email_address}</span><small>{email.accounts.length}</small>
        </button>)}
      </div>
    </aside>

    <main className="content">
      <section className="hero-card">
        <div>
          <p className="eyebrow">{query.trim() ? '全局搜索结果' : '邮箱详情'}</p>
          <h1>{query.trim() ? `搜索：${query}` : (selectedEmail?.email_address || '欢迎使用 Account Manager')}</h1>
        </div>
        {selectedEmail && !query.trim() && <button className="danger" onClick={() => removeEmail(selectedEmail.id)}><Trash2 size={16} />删除邮箱</button>}
      </section>

      <form className="account-form" onSubmit={saveAccount}>
        <select value={account.email_id || selectedId || ''} onChange={(e) => setAccount({ ...account, email_id: e.target.value })} required>
          <option value="">选择主邮箱</option>
          {emails.map((email) => <option key={email.id} value={email.id}>{email.email_address}</option>)}
        </select>
        <input placeholder="平台，如 TikTok" value={account.platform} onChange={(e) => setAccount({ ...account, platform: e.target.value })} required />
        <input placeholder="平台用户名" value={account.username} onChange={(e) => setAccount({ ...account, username: e.target.value })} required />
        <input placeholder="密码" value={account.password} onChange={(e) => setAccount({ ...account, password: e.target.value })} required />
        <input placeholder="2FA Secret（可选）" value={account.totp_secret || ''} onChange={(e) => setAccount({ ...account, totp_secret: e.target.value })} />
        <input placeholder="备用邮箱（可选）" value={account.recovery_email || ''} onChange={(e) => setAccount({ ...account, recovery_email: e.target.value })} />
        <button type="submit"><KeyRound size={16} />保存账号</button>
      </form>
      {message && <div className="toast">{message}</div>}

      <div className="cards-grid">
        {cards.map((item) => <article className="account-card" key={`${item.email_address}-${item.id}`}>
          <div className="card-top"><span className="platform">{item.platform}</span><button className="icon-btn" onClick={() => removeAccount(item.id)}><Trash2 size={16} /></button></div>
          <h3>{item.username}</h3>
          <p className="muted">主邮箱：{item.email_address}</p>
          <div className="secret-row"><span>密码</span><code>{visiblePasswords[item.id] ? item.password : '••••••••••••'}</code><button onClick={() => setVisiblePasswords({ ...visiblePasswords, [item.id]: !visiblePasswords[item.id] })}>{visiblePasswords[item.id] ? <EyeOff size={16} /> : <Eye size={16} />}</button></div>
          <div className="meta"><span>2FA</span><b>{item.totp_secret || '未填写'}</b></div>
          <div className="meta"><span>备用邮箱</span><b>{item.recovery_email || '未填写'}</b></div>
        </article>)}
        {!cards.length && <div className="empty">暂无数据，请先添加邮箱和平台账号。</div>}
      </div>
    </main>
  </div>;
}

createRoot(document.getElementById('root')).render(<App />);
