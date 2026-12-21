import { useEffect, useState } from 'react';
import { api } from './api.js';
import { t } from './i18n.js';

const base = '/api/v1/learning/';
const errorText = (e) => e.message || t('Xatolik yuz berdi');
function useLoad(path) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [version, setVersion] = useState(0);
  useEffect(() => {
    let live = true;
    setError('');
    api(base + path).then(v => { if (live) setData(v); }).catch(e => { if (live) setError(errorText(e)); });
    return () => { live = false; };
  }, [path, version]);
  return { data, error, reload: () => setVersion(v => v + 1) };
}
function Heading({ title, text }) {
  return <header className="learning-heading"><span>EDUTRACK</span><h1>{t(title)}</h1><p>{t(text)}</p></header>;
}
function Field({ label, ...props }) {
  return <label className="field"><span>{t(label)}</span><input {...props}/></label>;
}
function Notice({ error }) { return error ? <p role="alert" className="learning-error">{error}</p> : null; }

export function TopicPage({ user, notify }) {
  const { data, error, reload } = useLoad('topics/');
  const [courses, setCourses] = useState([]);
  const [topic, setTopic] = useState({ teaching: '', title: '', description: '', position: 0 });
  const [quiz, setQuiz] = useState({ topic: '', title: '', questions: [{ text: '', options: ['', ''], correct_index: 0 }] });
  const [editingTopic, setEditingTopic] = useState(null);
  const [editingQuiz, setEditingQuiz] = useState(null);
  const [answers, setAnswers] = useState({});
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (user.role !== 'STUDENT') api('/api/v1/courses/').then(setCourses).catch(e => notify(errorText(e), 'error')); }, [user.role, notify]);
  const save = async (event, path, body, reset, method = 'POST') => {
    event.preventDefault(); setBusy(true);
    try { await api(base + path, { method, body }); reset(); reload(); notify(t('Saqlandi')); }
    catch (e) { notify(errorText(e), 'error'); } finally { setBusy(false); }
  };
  const updateQuestion = (i, patch) => setQuiz(v => ({ ...v, questions: v.questions.map((q, j) => j === i ? { ...q, ...patch } : q) }));
  const remove = async path => {
    if (!window.confirm(t('O‘chirishni tasdiqlaysizmi?'))) return;
    try { await api(base + path, { method: 'DELETE' }); reload(); notify(t('Saqlandi')); }
    catch (e) { notify(errorText(e), 'error'); }
  };
  const submit = async (event, id) => {
    event.preventDefault(); setBusy(true);
    try {
      const result = await api(base + 'quizzes/' + id + '/submit/', { method: 'POST', body: { answers: answers[id] || {} } });
      notify(t('Natija') + ': ' + result.correct + '/' + result.total); reload();
      setAnswers(v => ({ ...v, [id]: {} }));
    } catch (e) { notify(errorText(e), 'error'); } finally { setBusy(false); }
  };
  return <div className="page-stack learning-page"><Heading title="Kurs mavzulari va testlar" text="Mavzularni o‘rganing va bilimlaringizni sinang."/><Notice error={error}/>
    {user.role !== 'STUDENT' && <section className="panel learning-panel">
      <h2>{t('Yangi mavzu')}</h2>
      <form className="form-grid" onSubmit={e => save(e, editingTopic ? 'topics/' + editingTopic + '/' : 'topics/', topic, () => { setTopic({ teaching: '', title: '', description: '', position: 0 }); setEditingTopic(null); }, editingTopic ? 'PATCH' : 'POST')}>
        <label className="field"><span>{t('Guruh va fan')}</span><select required disabled={!!editingTopic} value={topic.teaching} onChange={e => setTopic({ ...topic, teaching: e.target.value })}><option value="">{t('Tanlang')}</option>{courses.map(c => <option key={c.id} value={c.id}>{c.group.name} · {c.subject.name}</option>)}</select></label>
        <Field label="Mavzu nomi" required maxLength={180} value={topic.title} onChange={e => setTopic({ ...topic, title: e.target.value })}/>
        <Field label="Tartib raqami" type="number" min="0" max="100000" value={topic.position} onChange={e => setTopic({ ...topic, position: e.target.value })}/>
        <label className="field"><span>{t('Tavsif')}</span><textarea value={topic.description} onChange={e => setTopic({ ...topic, description: e.target.value })}/></label>
        <button disabled={busy} className="button button-primary">{t(editingTopic ? 'Saqlash' : 'Mavzu yaratish')}</button>
        {editingTopic && <button type="button" className="button button-secondary" onClick={() => { setEditingTopic(null); setTopic({ teaching: '', title: '', description: '', position: 0 }); }}>{t('Bekor qilish')}</button>}
      </form>
      <hr/><h2>{t('Test konstruktori')}</h2>
      <form className="learning-stack" onSubmit={e => save(e, editingQuiz ? 'quizzes/' + editingQuiz + '/' : 'quizzes/', { ...quiz, topic: Number(quiz.topic) }, () => { setQuiz({ topic: '', title: '', questions: [{ text: '', options: ['', ''], correct_index: 0 }] }); setEditingQuiz(null); }, editingQuiz ? 'PATCH' : 'POST')}>
        <label className="field"><span>{t('Mavzu')}</span><select required disabled={!!editingQuiz} value={quiz.topic} onChange={e => setQuiz({ ...quiz, topic: e.target.value })}><option value="">{t('Tanlang')}</option>{(data || []).map(v => <option key={v.id} value={v.id}>{v.subject} · {v.title}</option>)}</select></label>
        <Field label="Test nomi" required maxLength={180} value={quiz.title} onChange={e => setQuiz({ ...quiz, title: e.target.value })}/>
        {quiz.questions.map((q, i) => <fieldset key={i} className="learning-question"><legend>{t('Savol')} {i + 1}</legend>
          <Field label="Savol matni" required maxLength={500} value={q.text} onChange={e => updateQuestion(i, { text: e.target.value })}/>
          {q.options.map((o, j) => <Field key={j} label={t('Javob') + ' ' + (j + 1)} required maxLength={300} value={o} onChange={e => updateQuestion(i, { options: q.options.map((v, k) => k === j ? e.target.value : v) })}/>)}
          <label className="field"><span>{t('To‘g‘ri javob')}</span><select value={q.correct_index} onChange={e => updateQuestion(i, { correct_index: Number(e.target.value) })}>{q.options.map((_, j) => <option key={j} value={j}>{j + 1}</option>)}</select></label>
          {q.options.length < 8 && <button type="button" className="button button-secondary" onClick={() => updateQuestion(i, { options: [...q.options, ''] })}>{t('Javob qo‘shish')}</button>}
          {quiz.questions.length > 1 && <button type="button" className="button button-secondary" onClick={() => setQuiz(v => ({ ...v, questions: v.questions.filter((_, j) => j !== i) }))}>{t('Savolni olib tashlash')}</button>}
        </fieldset>)}
        <div className="learning-actions"><button type="button" className="button button-secondary" onClick={() => setQuiz(v => ({ ...v, questions: [...v.questions, { text: '', options: ['', ''], correct_index: 0 }] }))}>{t('Savol qo‘shish')}</button><button className="button button-primary" disabled={busy}>{t(editingQuiz ? 'Saqlash' : 'Testni e’lon qilish')}</button>
          {editingQuiz && <button type="button" className="button button-secondary" onClick={() => { setEditingQuiz(null); setQuiz({ topic: '', title: '', questions: [{ text: '', options: ['', ''], correct_index: 0 }] }); }}>{t('Bekor qilish')}</button>}
        </div>
      </form>
    </section>}
    {(data || []).map(item => <section key={item.id} className="panel learning-panel"><span className="course-code">{item.subject} · {item.group}</span><h2>{item.title}</h2><p>{item.description}</p>
      {user.role !== 'STUDENT' && <div className="learning-actions"><button className="button button-secondary" onClick={() => { setEditingTopic(item.id); setTopic({ teaching: item.teaching, title: item.title, description: item.description, position: item.position }); window.scrollTo(0, 0); }}>{t('Tahrirlash')}</button>
        {!item.quizzes.some(q => q.has_attempts) && <button className="button button-secondary" onClick={() => remove('topics/' + item.id + '/')}>{t('O‘chirish')}</button>}</div>}
      {item.quizzes.map(q => <form key={q.id} className="learning-stack" onSubmit={e => submit(e, q.id)}><h3>{q.title}</h3>
        {user.role !== 'STUDENT' && !q.has_attempts && <div className="learning-actions"><button type="button" className="button button-secondary" onClick={() => { setEditingQuiz(q.id); setQuiz({ topic: item.id, title: q.title, questions: q.questions.map(({ text, options, correct_index }) => ({ text, options, correct_index })) }); window.scrollTo(0, 0); }}>{t('Tahrirlash')}</button>
          <button type="button" className="button button-secondary" onClick={() => remove('quizzes/' + q.id + '/')}>{t('O‘chirish')}</button></div>}
        {q.questions.map((question, i) => <fieldset key={question.id} className="learning-question"><legend>{i + 1}. {question.text}</legend>
          {question.options.map((o, j) => <label className="learning-option" key={j}><input type="radio" name={'q-' + question.id} required={user.role === 'STUDENT'} disabled={user.role !== 'STUDENT'} checked={user.role === 'STUDENT' ? answers[q.id]?.[question.id] === j : question.correct_index === j} onChange={() => setAnswers(v => ({ ...v, [q.id]: { ...v[q.id], [question.id]: j } }))}/>{o}</label>)}
        </fieldset>)}
        {user.role === 'STUDENT' && <button disabled={busy} className="button button-primary">{t('Testni yakunlash')}</button>}
        {q.attempts.map(a => <small key={a.id}>{t('Natija')} {a.correct}/{a.total}</small>)}
      </form>)}
    </section>)}
    {data?.length === 0 && <p>{t('Hozircha ma’lumot yo‘q')}</p>}
  </div>;
}

export function Comments({ assignmentId, notify }) {
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState([]);
  const [body, setBody] = useState('');
  const [busy, setBusy] = useState(false);
  const path = base + 'assignments/' + assignmentId + '/comments/';
  const toggle = async () => {
    if (!open) { try { setItems(await api(path)); } catch (e) { notify(errorText(e), 'error'); return; } }
    setOpen(!open);
  };
  const submit = async e => {
    e.preventDefault(); setBusy(true);
    try { await api(path, { method: 'POST', body: { body } }); setBody(''); setItems(await api(path)); }
    catch (err) { notify(errorText(err), 'error'); } finally { setBusy(false); }
  };
  return <div className="learning-comments"><button type="button" className="button button-secondary" onClick={toggle}>{t('Izohlar')}</button>
    {open && <div className="learning-stack">{items.map(c => <div key={c.id}><strong>{c.author}</strong><p>{c.body}</p></div>)}
      <form onSubmit={submit} className="learning-stack"><label className="field"><span>{t('Izoh yozish')}</span><textarea required maxLength={2000} value={body} onChange={e => setBody(e.target.value)}/></label><button disabled={busy} className="button button-primary">{t('Yuborish')}</button></form>
    </div>}
  </div>;
}

export function ProgressPage({ notify }) {
  const { data, error } = useLoad('progress/');
  const issue = async id => {
    try {
      const c = await api(base + 'certificates/' + id + '/issue/', { method: 'POST', body: {} });
      const response = await fetch(base + 'certificates/' + c.id + '/pdf/');
      if (!response.ok) throw Error(t('Xatolik yuz berdi'));
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement('a'); link.href = url; link.download = 'certificate-' + c.id + '.pdf'; link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) { notify(errorText(e), 'error'); }
  };
  return <div className="page-stack learning-page"><Heading title="Rivojlanish" text="Fanlar bo‘yicha individual natijalaringiz."/><Notice error={error}/>
    {(data || []).map(row => <section key={row.teaching} className="panel learning-panel"><h2>{row.subject}</h2><p>{row.group} · {row.graded}/{row.assignments} {t('Baholangan ishlar')}</p>
      <div className="learning-meter"><span style={{ width: Math.min(100, row.percentage) + '%' }}/></div><strong>{row.percentage}%</strong>
      {!!row.history?.length && <div className="learning-history" aria-label={t('Oylik ko‘rsatkichlar')}>{row.history.map(point => <div key={point.month} className="learning-history-column"><small>{point.percentage}%</small><span style={{ height: Math.max(2, point.percentage) + 'px' }}/><small>{point.month}</small></div>)}</div>}
      <div className="learning-actions"><button className="button button-secondary" disabled={!row.graded || row.percentage < 60} onClick={() => issue(row.teaching)}>{t('Sertifikatni yuklash')}</button></div>
    </section>)}
  </div>;
}

export function CalendarPage() {
  const { data, error } = useLoad('calendar/');
  const [offset, setOffset] = useState(0);
  const monday = new Date(); monday.setHours(0, 0, 0, 0); monday.setDate(monday.getDate() - (monday.getDay() + 6) % 7 + offset * 7);
  const days = Array.from({ length: 7 }, (_, i) => { const d = new Date(monday); d.setDate(d.getDate() + i); return d; });
  const locale = document.documentElement.lang || 'uz';
  return <div className="page-stack learning-page"><Heading title="Kalendar" text="Haftalik darslar va topshiriq muddatlari."/><Notice error={error}/>
    <div className="learning-actions"><button className="button button-secondary" onClick={() => setOffset(v => v - 1)}>{t('Oldingi')}</button><button className="button button-secondary" onClick={() => setOffset(0)}>{t('Bugun')}</button><button className="button button-secondary" onClick={() => setOffset(v => v + 1)}>{t('Keyingi')}</button></div>
    <div className="learning-calendar">{days.map((d, i) => <section className="panel learning-panel" key={i}><h3>{new Intl.DateTimeFormat(locale, { weekday: 'long', day: 'numeric', month: 'short' }).format(d)}</h3>
      {(data || []).filter(e => e.kind === 'lesson' ? e.weekday === i : new Date(e.date).toDateString() === d.toDateString()).map(e => <article key={e.id} className="learning-event"><strong>{e.title}</strong><small>{e.group} · {e.kind === 'lesson' ? e.start + '–' + e.end : t('Topshirish muddati')}</small></article>)}
    </section>)}</div>
  </div>;
}

export function PreferencesPage({ notify }) {
  const { data, error, reload } = useLoad('preferences/');
  const [form, setForm] = useState(null);
  useEffect(() => { if (data) setForm(data); }, [data]);
  const submit = async e => {
    e.preventDefault();
    try { await api(base + 'preferences/', { method: 'POST', body: form }); reload(); notify(t('Saqlandi')); }
    catch (err) { notify(errorText(err), 'error'); }
  };
  return <div className="page-stack learning-page"><Heading title="Bildirishnoma sozlamalari" text="Xabar olish kanallarini tanlang."/><Notice error={error}/>
    {form && <form className="panel learning-panel learning-stack" onSubmit={submit}>
      <label className="learning-option"><input type="checkbox" checked={form.email_enabled} onChange={e => setForm({ ...form, email_enabled: e.target.checked })}/> Email</label>
      <label className="learning-option"><input type="checkbox" checked={form.telegram_enabled} onChange={e => setForm({ ...form, telegram_enabled: e.target.checked })}/> Telegram</label>
      {form.telegram_enabled && <Field label="Telegram chat ID" required value={form.telegram_chat_id} onChange={e => setForm({ ...form, telegram_chat_id: e.target.value })}/>}
      <button className="button button-primary">{t('Saqlash')}</button>
    </form>}
  </div>;
}
