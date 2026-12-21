import { useCallback, useEffect, useRef, useState } from 'react';
import {
  ArrowUpRight, Award, Bell, BellRing, BookMarked, BookOpen, CalendarCheck, CalendarDays,
  ChevronLeft, ChevronRight, History,
  Check, CheckCircle2, ChevronDown, CircleHelp, Clock3, Download, FileText,
  GraduationCap, LayoutDashboard, LogOut, Menu, MessageSquareText, Plus,
  ShieldCheck, Users, X, Upload, TrendingUp, ClipboardList, School, Send,
  NotebookPen, FolderOpen, ClipboardCheck, FileSpreadsheet, Pencil,
  UserRoundCheck, UserRoundX, CheckCheck, CalendarClock, KeyRound, UserRound, Search, Archive, RotateCcw, Trash2,
  BarChart3, Activity, FileDown, LockKeyhole, PieChart,
} from 'lucide-react';
import { api, downloadPdfReport, downloadReport, initializeSession } from './api.js';
import { CalendarPage, Comments, PreferencesPage, ProgressPage, TopicPage } from './Learning.jsx';
import { getLanguage, setLanguage, t, toggleTheme } from './i18n.js';

function AppearanceControls() {
  const [theme, setTheme] = useState(document.documentElement.dataset.theme);
  return <div className="appearance-controls">
    <select aria-label="Language" value={getLanguage()} onChange={e => setLanguage(e.target.value)}>
      <option value="uz">UZ</option><option value="en">EN</option><option value="ru">RU</option>
    </select>
    <button type="button" aria-label={theme === 'dark' ? 'Light theme' : 'Dark theme'} onClick={() => setTheme(toggleTheme())}>{theme === 'dark' ? '☀' : '☾'}</button>
  </div>;
}

const roleLabels = { STUDENT: 'O‘quvchi', TEACHER: 'O‘qituvchi', ADMIN: 'Administrator' };

function cx(...parts) { return parts.filter(Boolean).join(' '); }
const scanStatusLabels = {
  PENDING: 'Xavfsizlik tekshiruvi kutilmoqda — yuklab olish bloklangan',
  CLEAN: 'Xavfsizlik tekshiruvidan o‘tgan',
  INFECTED: 'Zararli kontent aniqlandi — fayl bloklangan',
  ERROR: 'Tekshiruv bajarilmadi — fayl bloklangan',
};
function scanStatusText(status) { return scanStatusLabels[status] || 'Tekshiruv holati noma’lum — fayl bloklangan'; }
function scanStatusClass(status) { return status === 'INFECTED' || status === 'ERROR' ? 'scan-blocked' : status === 'CLEAN' ? 'scan-clean' : 'scan-pending'; }
function formatDate(value, withTime = false) {
  if (!value) return '—';
  const date = new Date(value);
  return new Intl.DateTimeFormat('uz-UZ', withTime ? { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' } : { day: '2-digit', month: 'short', year: 'numeric' }).format(date);
}
function initials(user) {
  return `${user?.first_name?.[0] || user?.username?.[0] || 'E'}${user?.last_name?.[0] || ''}`.toUpperCase();
}
function getError(error) {
  if (error?.details && typeof error.details === 'object') {
    const first = Object.values(error.details)[0];
    if (Array.isArray(first)) return first[0];
    if (typeof first === 'string') return first;
  }
  return t(error?.message || 'Kutilmagan xatolik yuz berdi.');
}

function Brand({ compact = false }) {
  return <div className="brand-lockup">
    <div className="brand-mark"><GraduationCap size={21} strokeWidth={2.4} /></div>
    {!compact && <div className="brand-copy"><strong>EduTrack</strong><span>{t("LEARNING PLATFORM")}</span></div>}
  </div>;
}

function passwordResetFromHash() {
  const match = window.location.hash.match(/reset-password\/([^/]+)\/([^/]+)/);
  return match ? { uid: match[1], token: match[2] } : null;
}

function LoginScreen({ onLogin, onRegister, onForgotPassword, onResetPassword, busy, error, resetPayload }) {
  const [mode, setMode] = useState(resetPayload ? 'reset' : 'login');
  const [success, setSuccess] = useState('');
  const [form, setForm] = useState({ username: '', password: '', first_name: '', last_name: '', email: '', password_confirm: '' });
  useEffect(() => { if (resetPayload) { setMode('reset'); setSuccess(''); } }, [resetPayload]);
  const update = (key) => (event) => setForm((value) => ({ ...value, [key]: event.target.value }));
  const submit = async (event) => {
    event.preventDefault(); setSuccess('');
    if (mode === 'login') await onLogin({ username: form.username, password: form.password });
    else if (mode === 'register') await onRegister(form);
    else if (mode === 'forgot') {
      const result = await onForgotPassword({ email: form.email });
      if (result) setSuccess(result.message || 'Agar manzil faol hisobga biriktirilgan bo‘lsa, tiklash havolasi yuborildi.');
    } else if (mode === 'reset') {
      const result = await onResetPassword({ ...resetPayload, new_password: form.password, password_confirm: form.password_confirm });
      if (result) { setMode('login'); setForm((current) => ({ ...current, password: '', password_confirm: '' })); setSuccess('Parol yangilandi. Yangi parol bilan tizimga kiring.'); }
    }
  };
  const isRegister = mode === 'register';
  const isForgot = mode === 'forgot';
  const isReset = mode === 'reset';
  const title = isRegister ? 'Hisob yarating' : isForgot ? 'Parolni tiklash' : isReset ? 'Yangi parol o‘rnating' : 'Xush kelibsiz!';
  const subtitle = isRegister ? 'Yangi o‘quvchi hisobini oching.' : isForgot ? 'Email manzilingizga tiklash havolasini yuboramiz.' : isReset ? 'Yangi parolni ikki marta kiriting.' : 'Davom etish uchun hisobingizga kiring.';
  return <main className="auth-shell">
    <section className="auth-visual"><div className="auth-visual-inner"><Brand/><div className="auth-message"><span className="eyebrow light">{t("BILIMINGIZNI BOSHQARING")}</span><h1>{t('Ta’lim jarayoni —')} <em>{t('bitta joyda.')}</em></h1><p>{t("Vazifalar, dars jadvali, baholar va o‘quv natijalari. Barchasi tartibli, tushunarli va doimo yoningizda.")}</p></div><div className="auth-visual-foot"><span className="status-dot"/> {t("O‘qish va rivojlanish uchun yagona makon")}</div></div><div className="visual-orbit orbit-one"/><div className="visual-orbit orbit-two"/><div className="visual-grid"/><div className="floating-card floating-card-a"><div className="float-icon purple"><BookOpen size={17}/></div><div><strong>Matematika</strong><small>Bugun · 09:00</small></div><span className="float-check"><Check size={13}/></span></div><div className="floating-card floating-card-b"><div className="float-icon green"><TrendingUp size={17}/></div><div><strong>O‘zlashtirish</strong><small>+12% bu oy</small></div></div></section>
    <section className="auth-panel"><div className="auth-card"><div className="auth-mobile-brand"><Brand/></div><div className="auth-heading"><span className="eyebrow">{t("EDUTRACK HISOBI")}</span><h2>{t(title)}</h2><p>{t(subtitle)}</p></div>
      {error && <div className="form-alert" role="alert"><span>!</span>{error}</div>}{success && <div className="auth-success" role="status" aria-live="polite"><CheckCircle2 size={16}/>{success}</div>}
      <form className="auth-form" onSubmit={submit}>
        {isRegister && <><div className="form-row"><Field label="Ism" value={form.first_name} onChange={update('first_name')} placeholder="Ismingiz" required/><Field label="Familiya" value={form.last_name} onChange={update('last_name')} placeholder="Familiyangiz" required/></div><Field label="Elektron pochta" type="email" value={form.email} onChange={update('email')} placeholder="name@example.com" required/></>}
        {mode === 'login' && <Field label="Foydalanuvchi nomi" value={form.username} onChange={update('username')} placeholder="Username" autoComplete="username" required/>}
        {isForgot && <Field label="Elektron pochta" type="email" value={form.email} onChange={update('email')} placeholder="name@example.com" autoComplete="email" required/>}
        {isReset ? <><Field label="Yangi parol" type="password" value={form.password} onChange={update('password')} placeholder="Yangi parol" autoComplete="new-password" required/><Field label="Yangi parolni takrorlang" type="password" value={form.password_confirm} onChange={update('password_confirm')} placeholder="Parolni qayta kiriting" autoComplete="new-password" required/></> : (mode === 'login' || isRegister) && <><Field label="Parol" type="password" value={form.password} onChange={update('password')} placeholder="••••••••" autoComplete={mode === 'login' ? 'current-password' : 'new-password'} required/>{isRegister && <Field label="Parolni takrorlang" type="password" value={form.password_confirm} onChange={update('password_confirm')} placeholder="Parolni qayta kiriting" required/>}</>}
        <button className="button button-primary button-wide" type="submit" disabled={busy}>{busy ? <span className="spinner"/> : t(isRegister ? 'Hisob yaratish' : isForgot ? 'Tiklash havolasini yuborish' : isReset ? 'Parolni yangilash' : 'Tizimga kirish')}<ArrowUpRight size={17}/></button>
      </form>
      <div className="auth-switch">{mode === 'login' ? <><button onClick={() => { setMode('forgot'); setSuccess(''); }}>{t("Parolni unutdingizmi?")}</button><span className="auth-switch-separator">·</span>{t("Hisobingiz yo‘qmi?")} <button onClick={() => { setMode('register'); setSuccess(''); }}>{t("Ro‘yxatdan o‘tish")}</button></> : <button onClick={() => { setMode('login'); setSuccess(''); }}>{t("Tizimga kirishga qaytish")}</button>}</div>
      <div className="auth-demo"><ShieldCheck size={15}/><span>{t("Parolni tiklash havolasi email orqali yuboriladi. Mahalliy rejimda xat terminalda ko‘rinadi.")}</span></div>
    </div></section>
  </main>;
}
function Field({ label, type = 'text', value, onChange, placeholder, required = false, ...rest }) {
  return <label className="field"><span>{t(label)}</span><input type={type} value={value ?? ''} onChange={onChange} placeholder={t(placeholder)} required={required} {...rest}/></label>;
}
function SelectField({ label, value, onChange, options, placeholder = 'Tanlang', required = false }) {
  return <label className="field"><span>{t(label)}</span><select value={value ?? ''} onChange={onChange} required={required}><option value="">{t(placeholder)}</option>{options.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}</select></label>;
}
function TextAreaField({ label, value, onChange, placeholder, rows = 3, required = false }) {
  return <label className="field"><span>{t(label)}</span><textarea rows={rows} value={value ?? ''} onChange={onChange} placeholder={t(placeholder)} required={required}/></label>;
}
function PageHeader({ eyebrow, title, description, action }) {
  return <div className="page-header"><div><span className="eyebrow">{t(eyebrow)}</span><h1>{t(title)}</h1>{description && <p>{t(description)}</p>}</div>{action}</div>;
}
function StatCard({ icon: Icon, label, value, change, tone = 'blue', helper }) {
  return <article className="stat-card"><div className="stat-top"><span className={cx('stat-icon', tone)}><Icon size={18}/></span>{change && <span className="stat-change"><ArrowUpRight size={13}/>{change}</span>}</div><div className="stat-value">{value ?? '—'}</div><div className="stat-label">{t(label)}</div>{helper && <div className="stat-helper">{helper}</div>}</article>;
}
function EmptyState({ icon: Icon = FolderOpen, title = 'Hozircha ma’lumot yo‘q', text = 'Yangi ma’lumotlar paydo bo‘lganda shu yerda ko‘rinadi.' }) {
  return <div className="empty-state"><div className="empty-icon"><Icon size={22}/></div><strong>{t(title)}</strong><p>{t(text)}</p></div>;
}
function PaginationControls({ pagination, onChange }) {
  if (!pagination || pagination.pages <= 1) return null;
  return <nav className="pagination-controls" aria-label="Sahifalar bo‘yicha navigatsiya">
    <span>Jami {pagination.count} ta yozuv · {pagination.page}/{pagination.pages}-sahifa</span>
    <div>
      <button type="button" className="button button-secondary button-small" disabled={!pagination.has_previous} onClick={() => onChange(pagination.page - 1)}>{t("Oldingi")}</button>
      <button type="button" className="button button-secondary button-small" disabled={!pagination.has_next} onClick={() => onChange(pagination.page + 1)}>{t("Keyingi")}</button>
    </div>
  </nav>;
}
function ListSearch({ value = '', onSearch, placeholder = 'Qidirish...' }) {
  const [query, setQuery] = useState(value);
  useEffect(() => setQuery(value), [value]);
  const submit = (event) => { event.preventDefault(); onSearch(query.trim()); };
  return <form className="list-search" onSubmit={submit} role="search">
    <label><Search size={16} aria-hidden="true"/><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder={t(placeholder)} aria-label={placeholder}/></label>
    <button type="submit" className="button button-secondary button-small">{t("Qidirish")}</button>
    {value && <button type="button" className="button button-ghost button-small" onClick={() => { setQuery(''); onSearch(''); }}>{t("Tozalash")}</button>}
  </form>;
}
function StatusPill({ status }) {
  const graded = status === 'GRADED';
  const overdue = status === 'OVERDUE';
  return <span className={cx('status-pill', graded ? 'success' : overdue ? 'danger' : 'warning')}><span/>{t(graded ? 'Baholangan' : overdue ? 'Muddati o‘tgan' : status === 'SUBMITTED' ? 'Tekshirilmoqda' : 'Bajarilmagan')}</span>;
}
function DashboardPage({ user, data, navigate }) {
  const isStudent = user.role === 'STUDENT';
  const isTeacher = user.role === 'TEACHER';
  const stats = isStudent
    ? [{ label: 'Fanlarim', value: data?.courses, icon: BookOpen, tone: 'blue' }, { label: 'Vazifalar', value: data?.assignments, icon: ClipboardList, tone: 'violet' }, { label: 'Kutilayotgan', value: data?.pending, icon: Clock3, tone: 'orange' }, { label: 'O‘rtacha ball', value: data?.average_score == null ? '—' : `${data.average_score}%`, icon: Award, tone: 'green' }]
    : isTeacher
      ? [{ label: 'Guruhlar', value: data?.groups, icon: Users, tone: 'blue' }, { label: 'Fanlar', value: data?.subjects, icon: BookOpen, tone: 'violet' }, { label: 'O‘quvchilar', value: data?.students, icon: GraduationCap, tone: 'green' }, { label: 'Tekshiriladigan ishlar', value: data?.pending_submissions, icon: Clock3, tone: 'orange' }]
      : [{ label: 'O‘quvchilar', value: data?.students, icon: GraduationCap, tone: 'blue' }, { label: 'O‘qituvchilar', value: data?.teachers, icon: Users, tone: 'violet' }, { label: 'Guruhlar', value: data?.groups, icon: School, tone: 'green' }, { label: 'Tekshiriladigan ishlar', value: data?.pending_submissions, icon: Clock3, tone: 'orange' }];
  const displayName = user.first_name || user.full_name;
  return <div className="page-stack">
    <section className="welcome-banner"><div><span className="eyebrow light">{t("SIZNING O‘QUV MAKONINGIZ")}</span><h2>Salom, {displayName}!</h2><p>{t(isStudent ? 'Bugungi rejangizni ko‘rib chiqing va maqsadlaringiz sari davom eting.' : isTeacher ? 'Guruhlaringiz va o‘quvchilar ishlarini bir joydan boshqaring.' : 'Ta’lim platformasining umumiy holatini nazorat qiling.')}</p></div><div className="welcome-art"><div className="welcome-circle circle-one"/><div className="welcome-circle circle-two"/><div className="welcome-icon"><GraduationCap size={42}/></div></div></section>
    <div className="stats-grid">{stats.map((item) => <StatCard key={item.label} {...item}/>)}</div>
    <div className="content-grid dashboard-grid">
      <section className="panel"><div className="panel-heading"><div><h3>{t(isStudent ? 'Yaqinlashayotgan vazifalar' : 'So‘nggi topshiriqlar')}</h3><p>{t(isStudent ? 'Muddatlarni o‘tkazib yubormang' : 'Platformadagi oxirgi topshiriqlar')}</p></div><button className="text-button" onClick={() => navigate('assignments')}>{t("Barchasi")} <ArrowUpRight size={15}/></button></div>
        {((data?.upcoming || data?.recent_assignments) || []).length ? <div className="compact-list">{(data.upcoming || data.recent_assignments).slice(0, 5).map((item) => <div className="compact-item" key={item.id}><div className="list-icon"><BookMarked size={17}/></div><div className="compact-main"><strong>{item.title}</strong><span>{item.teaching?.subject?.name} · {item.teaching?.group?.name}</span></div><div className="compact-meta"><span>{formatDate(item.due_at)}</span>{isStudent && <StatusPill status={item.submission?.status || (new Date(item.due_at) < new Date() ? 'OVERDUE' : 'PENDING')}/>}</div></div>)}</div> : <EmptyState icon={ClipboardList} title={t("Topshiriqlar topilmadi")}/>}
      </section>
      <section className="panel"><div className="panel-heading"><div><h3>{t(isStudent ? 'E’lonlar' : 'Tezkor amallar')}</h3><p>{t(isStudent ? 'O‘qituvchilardan yangiliklar' : 'Ko‘p ishlatiladigan bo‘limlar')}</p></div><span className="panel-heading-icon"><Bell size={17}/></span></div>
        {isStudent ? (data?.announcements || []).length ? <div className="announcement-list">{data.announcements.map((item) => <article className="announcement-item" key={item.id}><div className="announcement-dot"/><div><strong>{item.title}</strong><p>{item.body}</p><small>{item.author} · {formatDate(item.created_at)}</small></div></article>)}</div> : <EmptyState icon={Bell} title={t("Yangi e’lon yo‘q")}/> : <div className="quick-actions">{(user.role === 'TEACHER' ? [{ label: 'Topshiriq yaratish', icon: Plus, page: 'assignments' }, { label: 'Ishlarni tekshirish', icon: ClipboardList, page: 'submissions' }, { label: 'Dars jadvali', icon: CalendarDays, page: 'schedule' }] : [{ label: 'Foydalanuvchilar', icon: Users, page: 'users' }, { label: 'Guruhlar', icon: School, page: 'groups' }, { label: 'Fanlar', icon: BookOpen, page: 'subjects' }]).map((item) => <button className="quick-action" key={item.label} onClick={() => navigate(item.page)}><span><item.icon size={17}/></span><strong>{t(item.label)}</strong><ArrowUpRight size={15}/></button>)}</div>}
      </section>
    </div>
  </div>;
}

function CoursesPage({ data }) {
  return <div className="page-stack"><PageHeader eyebrow="TA’LIM JARAYONI" title={t("Mening fanlarim")} description="Sizga biriktirilgan fanlar, guruhlar va o‘qituvchilar."/>
    {data?.length ? <div className="course-grid">{data.map((item) => <article className="course-card" key={item.id}><div className="course-card-top"><span className="course-symbol" style={{ background: `${item.subject.color}18`, color: item.subject.color }}><BookOpen size={21}/></span><span className="course-code">{item.subject.code}</span></div><h3>{item.subject.name}</h3><p>{item.group.name} · {item.group.code}</p><div className="course-card-foot"><div className="avatar avatar-small">{item.teacher.name.split(' ').map((part) => part[0]).slice(0, 2).join('')}</div><span>{item.teacher.name}</span><span className="course-arrow"><ArrowUpRight size={16}/></span></div></article>)}</div> : <EmptyState icon={BookOpen} title={t("Hozircha fan biriktirilmagan")} text="Administrator sizni guruhga biriktirgandan so‘ng fanlaringiz shu yerda ko‘rinadi."/>}
  </div>;
}

function AssignmentsPage({ user, items, courses, pagination, onPageChange, query, onSearch, onRefresh, notify }) {
  const [form, setForm] = useState({ teaching_assignment: '', title: '', description: '', due_at: '', max_score: '100', attachment: null });
  const [busy, setBusy] = useState(false);
  const isStudent = user.role === 'STUDENT';
  const [answers, setAnswers] = useState({});
  const [opened, setOpened] = useState(null);
  const updateForm = (key) => (event) => setForm((current) => ({ ...current, [key]: event.target.value }));
  const createAssignment = async (event) => {
    event.preventDefault(); setBusy(true);
    try {
      const payload = new FormData();
      Object.entries(form).forEach(([key, value]) => { if (value !== null && value !== '') payload.append(key, value); });
      await api('/api/v1/assignments/', { method: 'POST', body: payload });
      setForm({ teaching_assignment: '', title: '', description: '', due_at: '', max_score: '100', attachment: null });
      notify('Topshiriq yaratildi.'); onRefresh();
    } catch (error) { notify(getError(error), 'error'); }
    finally { setBusy(false); }
  };
  const submitAnswer = async (event, assignmentId) => {
    event.preventDefault(); setBusy(true);
    try {
      const values = answers[assignmentId] || {};
      const payload = new FormData();
      if (values.answer_text) payload.append('answer_text', values.answer_text);
      if (values.attachment) payload.append('attachment', values.attachment);
      await api(`/api/v1/assignments/${assignmentId}/submit/`, { method: 'POST', body: payload });
      notify('Javobingiz muvaffaqiyatli yuborildi.'); setOpened(null); onRefresh();
    } catch (error) { notify(getError(error), 'error'); }
    finally { setBusy(false); }
  };
  const updateAnswer = (id, key, value) => setAnswers((current) => ({ ...current, [id]: { ...current[id], [key]: value } }));
  return <div className="page-stack"><PageHeader eyebrow="TOPSHIRIQLAR" title={t("Vazifalar")} description={isStudent ? 'Vazifalarni ko‘ring, bajaring va natijalarni kuzating.' : 'Guruhlaringiz uchun vazifalar yarating va boshqaring.'}/>
    <ListSearch value={query} onSearch={onSearch} placeholder="Topshiriq, fan yoki guruh qidirish..."/>
    {!isStudent && <section className="panel form-panel"><div className="panel-heading"><div><h3><Plus size={17}/> {t("Yangi topshiriq")}</h3><p>{t("Vazifa tafsilotlarini kiriting va guruhga yuboring.")}</p></div></div><form onSubmit={createAssignment} className="form-grid"><SelectField label="Guruh va fan" value={form.teaching_assignment} onChange={updateForm('teaching_assignment')} required options={(courses || []).map((item) => ({ value: item.id, label: `${item.group.name} · ${item.subject.name}` }))}/><Field label="Topshiriq nomi" value={form.title} onChange={updateForm('title')} placeholder="Masalan: 3-amaliy ish" required/><Field label="Topshirish muddati" type="datetime-local" value={form.due_at} onChange={updateForm('due_at')} required/><Field label="Maksimal ball" type="number" min="1" max="10000" step="1" value={form.max_score} onChange={updateForm('max_score')} required/><div className="field-span"><TextAreaField label="Topshiriq tavsifi" value={form.description} onChange={updateForm('description')} placeholder="O‘quvchilar bajarishi kerak bo‘lgan vazifani tushuntiring..." required/></div><label className="upload-field"><Upload size={17}/><span>{form.attachment?.name || 'Qo‘shimcha fayl biriktirish'}</span><input type="file" onChange={(e) => setForm((current) => ({ ...current, attachment: e.target.files?.[0] || null }))}/></label><div className="form-actions"><button className="button button-primary" disabled={busy}><Plus size={16}/> {t("Topshiriqni yaratish")}</button></div></form></section>}
    {items?.length ? <div className="assignment-list">{items.map((item) => {
      const due = new Date(item.due_at) < new Date();
      const submitted = item.submission;
      const canSubmit = isStudent && !due && submitted?.status !== 'GRADED';
      return <article className="assignment-card" key={item.id}><div className="assignment-main"><div className="assignment-icon"><NotebookPen size={19}/></div><div className="assignment-info"><div className="assignment-title-row"><h3>{item.title}</h3>{isStudent ? <StatusPill status={submitted?.status || (due ? 'OVERDUE' : 'PENDING')}/> : <span className="course-code">{item.is_published ? 'E’LON QILINGAN' : 'QORALAMA'}</span>}</div><p>{item.description}</p><div className="assignment-meta"><span><BookOpen size={14}/>{item.teaching.subject.name}</span><span><Users size={14}/>{item.teaching.group.name}</span><span><Clock3 size={14}/>{formatDate(item.due_at, true)}</span><span><Award size={14}/>{item.max_score} ball</span></div>{item.has_attachment && (item.attachment_url ? <a className="file-link" href={item.attachment_url}><FileText size={14}/> {t("Topshiriq fayli")} <Download size={13}/></a> : <small className={cx('scan-status', scanStatusClass(item.attachment_scan_status))}>{scanStatusText(item.attachment_scan_status)}</small>)}{submitted?.status === 'GRADED' && <div className="graded-note"><Award size={15}/> Natija: <strong>{submitted.score}/{item.max_score}</strong>{submitted.feedback && <span>· {submitted.feedback}</span>}</div>}</div></div>
        {canSubmit && <div className="assignment-actions"><button className="button button-secondary" onClick={() => setOpened(opened === item.id ? null : item.id)}>{opened === item.id ? 'Yopish' : submitted ? 'Javobni yangilash' : 'Vazifani topshirish'} <ArrowUpRight size={15}/></button></div>}
        <Comments assignmentId={item.id} notify={notify}/>
        {opened === item.id && <form className="submission-form" onSubmit={(event) => submitAnswer(event, item.id)}><TextAreaField label="Javobingiz" rows={4} value={answers[item.id]?.answer_text || ''} onChange={(e) => updateAnswer(item.id, 'answer_text', e.target.value)} placeholder="Javobni shu yerga yozing..."/><label className="upload-field"><Upload size={17}/><span>{answers[item.id]?.attachment?.name || 'Fayl biriktirish (10 MB gacha)'}</span><input type="file" onChange={(e) => updateAnswer(item.id, 'attachment', e.target.files?.[0] || null)}/></label><button className="button button-primary" disabled={busy}><Send size={15}/> {t("Javobni yuborish")}</button></form>}
      </article>;
    })}</div> : <EmptyState icon={ClipboardList} title={t("Topshiriqlar mavjud emas")}/>}
    <PaginationControls pagination={pagination} onChange={onPageChange}/>
  </div>;
}

function SubmissionsPage({ items, pagination, onPageChange, query, onSearch, onRefresh, notify }) {
  const [grading, setGrading] = useState({});
  const [busyId, setBusyId] = useState(null);
  const grade = async (event, item) => {
    event.preventDefault(); setBusyId(item.id);
    try {
      const form = grading[item.id] || {};
      await api(`/api/v1/submissions/${item.id}/grade/`, { method: 'POST', body: { score: form.score, feedback: form.feedback || '' } });
      notify('Ish baholandi.'); onRefresh();
    } catch (error) { notify(getError(error), 'error'); }
    finally { setBusyId(null); }
  };
  return <div className="page-stack"><PageHeader eyebrow="BAHOLASH" title={t("Yuborilgan ishlar")} description="O‘quvchilar javoblarini tekshiring va baholang."/>
    <ListSearch value={query} onSearch={onSearch} placeholder="O‘quvchi yoki topshiriq qidirish..."/>
    {items?.length ? <div className="submission-list">{items.map((item) => <article className="panel submission-card" key={item.id}><div className="submission-head"><div className="avatar">{initials(item.student)}</div><div className="submission-student"><strong>{item.student.full_name}</strong><span>{item.assignment_title} · {item.subject} · {item.group}</span></div><StatusPill status={item.status}/></div><div className="submission-answer"><span className="eyebrow">{t("O‘QUVCHI JAVOBI")}</span><p>{item.answer_text || 'Matnli javob yuborilmagan.'}</p>{item.has_attachment && (item.attachment_url ? <a className="file-link" href={item.attachment_url}><FileText size={15}/> {t("Biriktirilgan fayl")} <Download size={14}/></a> : <small className={cx('scan-status', scanStatusClass(item.attachment_scan_status))}>{scanStatusText(item.attachment_scan_status)}</small>)}</div>
      {item.status === 'GRADED' ? <div className="graded-result"><Award size={17}/><strong>{item.score}/{item.max_score} ball</strong><span>{item.feedback || 'Izoh qoldirilmagan.'}</span></div> : <form className="grade-form" onSubmit={(event) => grade(event, item)}><Field label={`Baho (maks. ${item.max_score})`} type="number" min="0" max={item.max_score} step="0.01" value={grading[item.id]?.score ?? ''} onChange={(e) => setGrading((current) => ({ ...current, [item.id]: { ...current[item.id], score: e.target.value } }))} placeholder="0" required/><Field label="Izoh" value={grading[item.id]?.feedback || ''} onChange={(e) => setGrading((current) => ({ ...current, [item.id]: { ...current[item.id], feedback: e.target.value } }))} placeholder="O‘quvchiga fikr-mulohaza"/><button className="button button-primary" disabled={busyId === item.id}><Check size={16}/> {t("Baholash")}</button></form>}
    </article>)}</div> : <EmptyState icon={ClipboardList} title={t("Tekshiriladigan ishlar yo‘q")} text="O‘quvchilar topshiriq yuborganda ular shu yerda paydo bo‘ladi."/>}
    <PaginationControls pagination={pagination} onChange={onPageChange}/>
  </div>;
}

function GradesPage({ data, onPageChange }) {
  return <div className="page-stack"><PageHeader eyebrow="NATIJALAR" title={t("Baholarim")} description="Barcha fanlar bo‘yicha baholangan ishlaringiz."/>
    <div className="stats-grid grades-stats"><StatCard icon={Award} label="O‘rtacha natija" value={data?.average == null ? '—' : `${data.average}%`} tone="green"/><StatCard icon={CheckCircle2} label="Baholangan ishlar" value={data?.pagination?.count ?? data?.items?.length ?? 0} tone="blue"/></div>
    {data?.items?.length ? <div className="panel table-panel"><div className="panel-heading"><div><h3>{t("Baholash tarixi")}</h3><p>{data.pagination?.count ?? data.items.length} ta baholangan ish</p></div></div><div className="table-wrap"><table><thead><tr><th>{t("Topshiriq")}</th><th>{t("Fan")}</th><th>{t("Sana")}</th><th>{t("Natija")}</th><th>{t("Izoh")}</th></tr></thead><tbody>{data.items.map((item) => <tr key={item.id}><td><strong>{item.assignment_title}</strong></td><td>{item.subject}</td><td>{formatDate(item.graded_at)}</td><td><span className="score-label">{item.score}/{item.max_score}</span></td><td className="feedback-cell">{item.feedback || '—'}</td></tr>)}</tbody></table></div></div> : <EmptyState icon={Award} title={t("Hali baholar yo‘q")} text="O‘qituvchi topshiriqlaringizni baholagandan so‘ng natijalar shu yerda chiqadi."/>}
    <PaginationControls pagination={data?.pagination} onChange={onPageChange}/>
  </div>;
}

function SchedulePage({ items }) {
  const days = ['Dushanba', 'Seshanba', 'Chorshanba', 'Payshanba', 'Juma', 'Shanba', 'Yakshanba'];
  return <div className="page-stack"><PageHeader eyebrow="REJALASHTIRISH" title={t("Dars jadvali")} description="Haftalik darslaringiz va mashg‘ulot vaqtlarini ko‘ring."/>
    {items?.length ? <div className="schedule-grid">{days.map((day, index) => { const entries = items.filter((item) => item.weekday === index); return <section className={cx('schedule-day', entries.length && 'has-events')} key={day}><div className="schedule-day-head"><strong>{day}</strong><span>{entries.length} ta dars</span></div>{entries.length ? entries.map((item) => <article className="schedule-event" key={item.id}><div className="event-time">{item.start_time}<span>{item.end_time}</span></div><div><strong>{item.teaching.subject.name}</strong><span>{item.teaching.group.name}</span><small>{item.teaching.teacher.name}{item.room ? ` · ${item.room}-xona` : ''}</small></div></article>) : <div className="schedule-empty">{t("Dars yo‘q")}</div>}</section>; })}</div> : <EmptyState icon={CalendarDays} title={t("Dars jadvali hali tuzilmagan")}/>}
  </div>;
}

function MaterialsPage({ items, user, courses, pagination, onPageChange, query, onSearch, onRefresh, notify }) {
  const [form, setForm] = useState({ teaching_assignment: '', title: '', description: '', file: null });
  const [busy, setBusy] = useState(false);
  const canUpload = ['TEACHER', 'ADMIN'].includes(user?.role);
  const update = (key) => (event) => setForm((current) => ({ ...current, [key]: event.target.value }));
  const submit = async (event) => {
    event.preventDefault(); setBusy(true);
    try {
      const payload = new FormData();
      Object.entries(form).forEach(([key, value]) => { if (value !== null && value !== '') payload.append(key, value); });
      await api('/api/v1/materials/', { method: 'POST', body: payload });
      setForm({ teaching_assignment: '', title: '', description: '', file: null });
      notify('Material yuklandi va xavfsizlik tekshiruviga yuborildi.'); onRefresh();
    } catch (error) { notify(getError(error), 'error'); }
    finally { setBusy(false); }
  };
  return <div className="page-stack"><PageHeader eyebrow="O‘QUV RESURSLARI" title={t("Materiallar")} description="Fanlaringiz bo‘yicha ulashilgan fayllar va o‘quv qo‘llanmalar."/>
    <ListSearch value={query} onSearch={onSearch} placeholder="Material, fan yoki guruh qidirish..."/>
    {canUpload && <section className="panel form-panel"><div className="panel-heading"><div><h3><Upload size={17}/> {t("Material yuklash")}</h3><p>{t("Faylni tegishli guruh va fanga biriktiring (10 MB gacha).")}</p></div></div><form className="form-grid" onSubmit={submit}><SelectField label="Guruh va fan" value={form.teaching_assignment} onChange={update('teaching_assignment')} options={(courses || []).map((item) => ({ value: item.id, label: `${item.group.name} · ${item.subject.name}` }))} required/><Field label="Material nomi" value={form.title} onChange={update('title')} placeholder="Dars uchun qo‘llanma" required/><div className="field-span"><TextAreaField label="Tavsif" value={form.description} onChange={update('description')} placeholder="Material haqida qisqacha..." rows={2}/></div><label className="upload-field"><Upload size={17}/><span>{form.file?.name || 'Fayl tanlash'}</span><input type="file" accept=".pdf,.doc,.docx,.ppt,.pptx,.txt,.zip,.jpg,.jpeg,.png" onChange={(e) => setForm((current) => ({ ...current, file: e.target.files?.[0] || null }))} required/></label><div className="form-actions"><button className="button button-primary" disabled={busy}><Upload size={15}/> {t("Materialni yuklash")}</button></div></form></section>}
    {items?.length ? <div className="material-grid">{items.map((item) => <article className="material-card" key={item.id}><div className="material-icon"><FileText size={21}/></div><div className="material-content"><h3>{item.title}</h3><p>{item.description || 'Qo‘shimcha tavsif berilmagan.'}</p><div className="material-meta"><span>{item.subject}</span><span>{item.group}</span></div><small>{item.uploaded_by} · {formatDate(item.created_at)}</small><small className={cx('scan-status', scanStatusClass(item.scan_status))}>{scanStatusText(item.scan_status)}</small></div>{item.download_url ? <a className="icon-button" href={item.download_url} title={t("Yuklab olish")}><Download size={17}/></a> : <span className="icon-button disabled" title="Fayl tekshiruvdan o‘tmaguncha yuklab bo‘lmaydi"><LockKeyhole size={17}/></span>}</article>)}</div> : <EmptyState icon={FolderOpen} title={t("Materiallar yo‘q")} text="O‘qituvchi material joylaganda ular shu yerda ko‘rinadi."/>}
    <PaginationControls pagination={pagination} onChange={onPageChange}/>
  </div>;
}

function AnnouncementsPage({ items, user, courses, pagination, onPageChange, query, onSearch, onRefresh, notify }) {
  const [form, setForm] = useState({ title: '', body: '', group: '' });
  const [busy, setBusy] = useState(false);
  const canCreate = ['TEACHER', 'ADMIN'].includes(user.role);
  const update = (key) => (event) => setForm((current) => ({ ...current, [key]: event.target.value }));
  const submit = async (event) => {
    event.preventDefault(); setBusy(true);
    try { await api('/api/v1/announcements/', { method: 'POST', body: form }); setForm({ title: '', body: '', group: '' }); notify('E’lon joylandi.'); onRefresh(); }
    catch (error) { notify(getError(error), 'error'); }
    finally { setBusy(false); }
  };
  const groups = [...new Map((courses || []).map((item) => [item.group.id, item.group])).values()];
  return <div className="page-stack"><PageHeader eyebrow="YANGILIKLAR" title={t("E’lonlar")} description="Muhim xabarlar va o‘quv jarayoniga oid yangiliklar."/>
    <ListSearch value={query} onSearch={onSearch} placeholder="E’lonlarni qidirish..."/>
    {canCreate && <section className="panel form-panel"><div className="panel-heading"><div><h3><MessageSquareText size={17}/> {t("Yangi e’lon")}</h3><p>{t("Kerakli guruhga xabar yuboring.")}</p></div></div><form className="form-grid" onSubmit={submit}><Field label="Sarlavha" value={form.title} onChange={update('title')} placeholder="E’lon sarlavhasi" required/><SelectField label="Guruh" value={form.group} onChange={update('group')} options={groups.map((item) => ({ value: item.id, label: item.name }))} placeholder="Barcha guruhlar (faqat admin)" required={user.role === 'TEACHER'}/><div className="field-span"><TextAreaField label="Xabar matni" value={form.body} onChange={update('body')} placeholder="E’lon matnini yozing..." required/></div><div className="form-actions"><button className="button button-primary" disabled={busy}><Send size={15}/> {t("E’lonni joylash")}</button></div></form></section>}
    {items?.length ? <div className="announcement-feed">{items.map((item) => <article className="panel feed-card" key={item.id}><div className="feed-icon"><Bell size={18}/></div><div className="feed-content"><div className="feed-meta"><span>{item.group}</span><time>{formatDate(item.created_at, true)}</time></div><h3>{item.title}</h3><p>{item.body}</p><small>{item.author}</small></div></article>)}</div> : <EmptyState icon={Bell} title={t("Hozircha e’lonlar yo‘q")}/>}
    <PaginationControls pagination={pagination} onChange={onPageChange}/>
  </div>;
}

function AttendancePage({ data, user, pagination, onPageChange, onRefresh, notify }) {
  const [teachingId, setTeachingId] = useState('');
  const [attendanceDate, setAttendanceDate] = useState(() => {
    const now = new Date();
    return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
  });
  const [marks, setMarks] = useState({});
  const [busy, setBusy] = useState(false);
  const isStudent = user.role === 'STUDENT';
  const roster = (data?.teachings || []).find((item) => String(item.teaching.id) === String(teachingId));
  const statusLabels = { PRESENT: 'Qatnashdi', ABSENT: 'Kelmagan', LATE: 'Kechikdi', EXCUSED: 'Sababli' };

  useEffect(() => {
    if (!teachingId && data?.teachings?.length) setTeachingId(String(data.teachings[0].teaching.id));
  }, [data, teachingId]);

  useEffect(() => {
    if (!roster) { setMarks({}); return; }
    const next = {};
    roster.students.forEach((student) => { next[student.id] = { status: 'PRESENT', note: '' }; });
    (data?.items || []).forEach((item) => {
      if (item.date === attendanceDate && item.teaching.id === Number(teachingId)) {
        next[item.student.id] = { status: item.status, note: item.note || '' };
      }
    });
    setMarks(next);
  }, [data, roster, teachingId, attendanceDate]);

  const saveAttendance = async (event) => {
    event.preventDefault();
    if (!roster?.students?.length) { notify('Tanlangan guruhda faol o‘quvchilar yo‘q.', 'error'); return; }
    setBusy(true);
    try {
      const records = roster.students.map((student) => ({
        student_id: student.id,
        status: marks[student.id]?.status || 'PRESENT',
        note: marks[student.id]?.note || '',
      }));
      const result = await api('/api/v1/attendance/', {
        method: 'POST', body: { teaching_assignment: Number(teachingId), date: attendanceDate, records },
      });
      notify(`${result.saved} ta davomat yozuvi saqlandi.`);
      onRefresh();
    } catch (error) { notify(getError(error), 'error'); }
    finally { setBusy(false); }
  };

  if (isStudent) {
    return <div className="page-stack">
      <PageHeader eyebrow="O‘QUV JARAYONI" title={t("Davomatim")} description="Darslarda qatnashish tarixingiz va qayd etilgan holatlar."/>
      {data?.items?.length ? <section className="panel table-panel">
        <div className="panel-heading"><div><h3><ClipboardCheck size={17}/> {t("Davomat tarixi")}</h3><p>{pagination?.count ?? data.items.length} ta qayd</p></div></div>
        <div className="table-wrap"><table><thead><tr><th>{t("Sana")}</th><th>{t("Fan")}</th><th>{t("Guruh")}</th><th>{t("Holat")}</th><th>{t("Izoh")}</th></tr></thead><tbody>
          {data.items.map((item) => <tr key={item.id}><td>{formatDate(item.date)}</td><td>{item.teaching.subject.name}</td><td>{item.teaching.group.name}</td><td><span className={cx('status-pill', item.status === 'PRESENT' ? 'success' : item.status === 'ABSENT' ? 'danger' : 'warning')}><span/>{statusLabels[item.status]}</span></td><td>{item.note || '—'}</td></tr>)}
        </tbody></table></div>
      </section> : <EmptyState icon={ClipboardCheck} title={t("Davomat qaydlari hali yo‘q")} text="O‘qituvchi davomatni belgilaganidan so‘ng tarix shu yerda ko‘rinadi."/>}
      <PaginationControls pagination={pagination} onChange={onPageChange}/>
    </div>;
  }

  return <div className="page-stack">
    <PageHeader eyebrow="O‘QUV JARAYONI" title={t("Davomat boshqaruvi")} description="Guruh va fan bo‘yicha o‘quvchilar davomatini belgilang."/>
    <section className="panel form-panel">
      <div className="panel-heading"><div><h3><CalendarClock size={17}/> {t("Mashg‘ulotni tanlash")}</h3><p>{t("Davomat sanasi va fan-guruh biriktiruvini belgilang.")}</p></div></div>
      <div className="form-grid">
        <SelectField label="Fan · guruh · o‘qituvchi" value={teachingId} onChange={(e) => setTeachingId(e.target.value)} options={(data?.teachings || []).map((item) => ({ value: item.teaching.id, label: `${item.teaching.subject.name} · ${item.teaching.group.name}` }))} placeholder="Mashg‘ulotni tanlang" required/>
        <Field label="Sana" type="date" value={attendanceDate} onChange={(e) => setAttendanceDate(e.target.value)} required/>
      </div>
    </section>
    {roster?.students?.length ? <form className="panel table-panel" onSubmit={saveAttendance}>
      <div className="panel-heading"><div><h3><Users size={17}/> {t("O‘quvchilar ro‘yxati")}</h3><p>{roster.students.length} nafar o‘quvchi · {formatDate(attendanceDate)}</p></div><button className="button button-primary" disabled={busy}><Check size={15}/> {t("Davomatni saqlash")}</button></div>
      <div className="table-wrap"><table><thead><tr><th>{t("O‘quvchi")}</th><th>{t("Login")}</th><th>{t("Holat")}</th><th>{t("Izoh")}</th></tr></thead><tbody>
        {roster.students.map((student) => <tr key={student.id}><td><div className="user-cell"><span className="avatar avatar-small">{initials(student)}</span><strong>{student.full_name}</strong></div></td><td>@{student.username}</td><td><select className="attendance-select" value={marks[student.id]?.status || 'PRESENT'} onChange={(e) => setMarks((current) => ({ ...current, [student.id]: { ...current[student.id], status: e.target.value } }))}>{Object.entries(statusLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></td><td><input className="attendance-note" value={marks[student.id]?.note || ''} onChange={(e) => setMarks((current) => ({ ...current, [student.id]: { ...current[student.id], note: e.target.value } }))} placeholder="Ixtiyoriy izoh"/></td></tr>)}
      </tbody></table></div>
      <div className="attendance-footer"><span>{t("Holatlar: qatnashdi, kelmagan, kechikdi yoki sababli.")}</span><button className="button button-primary" disabled={busy}><Check size={15}/> {busy ? 'Saqlanmoqda...' : 'Davomatni saqlash'}</button></div>
    </form> : <EmptyState icon={Users} title={t("O‘quvchilar topilmadi")} text="Avval administrator guruhga o‘quvchilarni biriktirishi kerak."/>}
  </div>;
}

function NotificationsPage({ data, pagination, onPageChange, onRefresh, notify }) {
  const [busy, setBusy] = useState(false);
  const markRead = async (id) => {
    try { await api(`/api/v1/notifications/${id}/read/`, { method: 'POST', body: {} }); onRefresh(); }
    catch (error) { notify(getError(error), 'error'); }
  };
  const markAll = async () => {
    setBusy(true);
    try { const result = await api('/api/v1/notifications/read-all/', { method: 'POST', body: {} }); notify(`${result.updated} ta bildirishnoma o‘qilgan deb belgilandi.`); onRefresh(); }
    catch (error) { notify(getError(error), 'error'); }
    finally { setBusy(false); }
  };
  return <div className="page-stack">
    <PageHeader eyebrow="XABARLAR" title={t("Bildirishnomalar")} description="Topshiriqlar, baholar, davomat va e’lonlar bo‘yicha xabarlar." action={data?.unread_count > 0 ? <button className="button button-secondary" onClick={markAll} disabled={busy}><CheckCheck size={15}/> {t("Barchasini o‘qildi qilish")}</button> : null}/>
    {data?.items?.length ? <div className="notification-list">{data.items.map((item) => <article className={cx('panel notification-card', !item.is_read && 'unread')} key={item.id}>
      <div className="notification-icon"><BellRing size={17}/></div><div className="notification-copy"><div className="notification-meta"><span>{item.actor}</span><time>{formatDate(item.created_at, true)}</time></div><h3>{item.title}</h3><p>{item.body}</p><div className="notification-actions"><span className={cx('notification-kind', item.kind.toLowerCase())}>{item.kind === 'GRADE' ? 'Baho' : item.kind === 'ASSIGNMENT' ? 'Topshiriq' : item.kind === 'ATTENDANCE' ? 'Davomat' : item.kind === 'ANNOUNCEMENT' ? 'E’lon' : 'Tizim'}</span>{!item.is_read && <button className="text-action" onClick={() => markRead(item.id)}>{t("O‘qildi deb belgilash")}</button>}</div></div>
    </article>)}</div> : <EmptyState icon={Bell} title={t("Yangi bildirishnomalar yo‘q")} text="Yangi xabarlar kelganda shu bo‘limda paydo bo‘ladi."/>}
    <PaginationControls pagination={pagination} onChange={onPageChange}/>
  </div>;
}

function MiniBarChart({ items, valueKey, labelKey = 'label', tone = 'blue' }) {
  const max = Math.max(1, ...(items || []).map((item) => Number(item[valueKey] || 0)));
  return <div className="mini-chart">{(items || []).map((item) => <div className="mini-chart-column" key={item.month || item[labelKey]}>
    <div className="mini-chart-value">{item[valueKey] || 0}</div>
    <div className="mini-chart-track"><div className={cx('mini-chart-bar', tone)} style={{ height: `${Math.max(3, Number(item[valueKey] || 0) / max * 100)}%` }}/></div>
    <span>{item[labelKey]}</span>
  </div>)}</div>;
}

function AdminAnalyticsPage({ data }) {
  const totals = data?.totals || {};
  const stats = [
    { label: 'Faol o‘quvchilar', value: totals.students, icon: GraduationCap, tone: 'blue' },
    { label: 'Faol o‘qituvchilar', value: totals.teachers, icon: Users, tone: 'violet' },
    { label: 'Davomat qaydlari', value: totals.attendance_records, icon: ClipboardCheck, tone: 'green' },
    { label: 'Baholangan ishlar', value: totals.graded_submissions, icon: Award, tone: 'orange' },
  ];
  const attendance = Object.entries(data?.attendance_breakdown || {}).map(([key, value]) => ({
    label: ({ PRESENT: 'Qatnashdi', ABSENT: 'Kelmagan', LATE: 'Kechikdi', EXCUSED: 'Sababli' })[key] || key,
    value,
    tone: key.toLowerCase(),
  }));
  const topGroupCount = Math.max(1, ...(data?.top_groups || []).map((item) => item.students));
  return <div className="page-stack">
    <PageHeader eyebrow="ADMINISTRATOR ANALITIKASI" title={t("Analitika")} description="Platformadagi o‘quv jarayoni va foydalanuvchilar bo‘yicha umumiy ko‘rsatkichlar."/>
    <div className="stats-grid">{stats.map((item) => <StatCard key={item.label} {...item}/>)}</div>
    <div className="analytics-grid">
      <section className="panel analytics-panel"><div className="panel-heading"><div><h3><Activity size={17}/> {t("Oylik faollik")}</h3><p>{t("Davomat qaydlari, oxirgi 6 oy")}</p></div></div><MiniBarChart items={data?.monthly || []} valueKey="attendance"/></section>
      <section className="panel analytics-panel"><div className="panel-heading"><div><h3><BarChart3 size={17}/> {t("Baholash taqsimoti")}</h3><p>{t("Baholangan topshiriqlar natijasi")}</p></div></div><MiniBarChart items={data?.grade_distribution || []} valueKey="total" tone="violet"/></section>
      <section className="panel analytics-panel"><div className="panel-heading"><div><h3><PieChart size={17}/> {t("Davomat holatlari")}</h3><p>{t("Jami qaydlar bo‘yicha taqsimot")}</p></div></div>
        {attendance.length ? <div className="analytics-breakdown">{attendance.map((item) => <div className="breakdown-row" key={item.label}><span className={cx('breakdown-dot', item.tone)}/><span>{item.label}</span><strong>{item.value}</strong></div>)}</div> : <EmptyState title={t("Davomat ma’lumoti yo‘q")}/>}
      </section>
      <section className="panel analytics-panel"><div className="panel-heading"><div><h3><Users size={17}/> {t("Guruhlar faolligi")}</h3><p>{t("O‘quvchilar soni bo‘yicha yetakchi guruhlar")}</p></div></div>
        {data?.top_groups?.length ? <div className="analytics-breakdown">{data.top_groups.map((item) => <div className="group-rank" key={item.name}><span>{item.name}</span><div className="group-rank-track"><i style={{ width: `${Math.max(2, item.students / topGroupCount * 100)}%` }}/></div><strong>{item.students}</strong></div>)}</div> : <EmptyState title={t("Guruhlar mavjud emas")}/>}
      </section>
    </div>
    <section className="panel table-panel"><div className="panel-heading"><div><h3>{t("Oylik ko‘rsatkichlar")}</h3><p>{t("Yangi foydalanuvchilar va baholangan ishlar")}</p></div></div><div className="table-wrap"><table><thead><tr><th>Oy</th><th>{t("Davomat")}</th><th>{t("Baholangan ishlar")}</th><th>{t("Yangi foydalanuvchilar")}</th></tr></thead><tbody>{(data?.monthly || []).map((item) => <tr key={item.month}><td><strong>{item.month}</strong></td><td>{item.attendance}</td><td>{item.graded_submissions}</td><td>{item.new_users}</td></tr>)}</tbody></table></div></section>
    <div className="report-note"><Activity size={17}/><span>O‘rtacha baho: {data?.average_grade_percent == null ? 'Hozircha hisoblanmagan' : `${data.average_grade_percent}%`}. Faol bo‘lmagan foydalanuvchilar: {totals.inactive_users || 0}.</span></div>
  </div>;
}

function ProfilePage({ data, onSessionUpdate, notify }) {
  const [form, setForm] = useState({ first_name: '', last_name: '', email: '', phone: '' });
  const [passwordForm, setPasswordForm] = useState({ current_password: '', new_password: '', password_confirm: '' });
  const [busy, setBusy] = useState('');
  useEffect(() => {
    if (data) setForm({ first_name: data.first_name || '', last_name: data.last_name || '', email: data.email || '', phone: data.phone || '' });
  }, [data]);
  const update = (setter, key) => (event) => setter((current) => ({ ...current, [key]: event.target.value }));
  const saveProfile = async (event) => {
    event.preventDefault(); setBusy('profile');
    try {
      const result = await api('/api/v1/profile/', { method: 'PATCH', body: form });
      onSessionUpdate(result); notify('Profil ma’lumotlari saqlandi.');
    } catch (error) { notify(getError(error), 'error'); }
    finally { setBusy(''); }
  };
  const changePassword = async (event) => {
    event.preventDefault(); setBusy('password');
    try {
      await api('/api/v1/profile/password/', { method: 'POST', body: passwordForm });
      setPasswordForm({ current_password: '', new_password: '', password_confirm: '' });
      notify('Parol muvaffaqiyatli yangilandi.');
    } catch (error) { notify(getError(error), 'error'); }
    finally { setBusy(''); }
  };
  return <div className="page-stack">
    <PageHeader eyebrow="SHAXSIY SOZLAMALAR" title={t("Mening profilim")} description="Shaxsiy ma’lumotlaringiz va hisob xavfsizligini boshqaring."/>
    <section className="panel form-panel"><div className="profile-heading"><div className="avatar profile-avatar">{initials(data)}</div><div><h3>{data?.full_name || 'Foydalanuvchi'}</h3><p>{roleLabels[data?.role] || ''} · @{data?.username}</p></div></div>
      <form className="form-grid" onSubmit={saveProfile}><Field label="Ism" value={form.first_name} onChange={update(setForm, 'first_name')} required/><Field label="Familiya" value={form.last_name} onChange={update(setForm, 'last_name')} required/><Field label="Elektron pochta" type="email" value={form.email} onChange={update(setForm, 'email')} required/><Field label="Telefon" value={form.phone} onChange={update(setForm, 'phone')} placeholder="+998..."/><div className="form-actions"><button className="button button-primary" disabled={busy === 'profile'}><Pencil size={15}/>{busy === 'profile' ? 'Saqlanmoqda...' : 'Profilni saqlash'}</button></div></form>
    </section>
    <section className="panel form-panel"><div className="panel-heading"><div><h3><LockKeyhole size={17}/> {t("Parolni o‘zgartirish")}</h3><p>{t("Hisobingiz uchun yangi va kuchli parol belgilang.")}</p></div></div>
      <form className="form-grid" onSubmit={changePassword}><Field label="Joriy parol" type="password" value={passwordForm.current_password} onChange={update(setPasswordForm, 'current_password')} autoComplete="current-password" required/><Field label="Yangi parol" type="password" value={passwordForm.new_password} onChange={update(setPasswordForm, 'new_password')} autoComplete="new-password" required/><Field label="Yangi parolni takrorlang" type="password" value={passwordForm.password_confirm} onChange={update(setPasswordForm, 'password_confirm')} autoComplete="new-password" required/><div className="form-actions"><button className="button button-primary" disabled={busy === 'password'}><KeyRound size={15}/>{busy === 'password' ? 'Yangilanmoqda...' : 'Parolni yangilash'}</button></div></form>
    </section>
  </div>;
}

function ReportsPage({ user, notify }) {
  const [busy, setBusy] = useState('');
  const reports = [
    { id: 'grades', title: 'Baholar hisoboti', description: 'Topshiriqlar, o‘quvchilar ballari va o‘qituvchi izohlari.', icon: Award },
    { id: 'attendance', title: 'Davomat hisoboti', description: 'Sana, fan, guruh va qatnashish holatlari.', icon: ClipboardCheck },
    ...(user.role === 'ADMIN' ? [
      { id: 'users', title: 'Foydalanuvchilar hisoboti', description: 'Hisoblar, rollar va faol holati bo‘yicha ro‘yxat.', icon: Users },
      { id: 'overview', title: 'Umumiy PDF hisoboti', description: 'Platforma bo‘yicha asosiy ko‘rsatkichlar.', icon: BarChart3 },
    ] : []),
  ];
  const download = async (kind, format) => {
    const key = `${kind}-${format}`; setBusy(key);
    try {
      const result = format === 'pdf' ? await downloadPdfReport(kind) : await downloadReport(kind);
      const url = window.URL.createObjectURL(result.blob);
      const anchor = document.createElement('a'); anchor.href = url; anchor.download = result.filename;
      document.body.appendChild(anchor); anchor.click(); anchor.remove();
      window.setTimeout(() => window.URL.revokeObjectURL(url), 1000);
      notify(`${format.toUpperCase()} hisobot yuklab olindi.`);
    } catch (error) { notify(getError(error), 'error'); }
    finally { setBusy(''); }
  };
  return <div className="page-stack">
    <PageHeader eyebrow="TAHLIL VA HISOBOT" title={t("Hisobotlar")} description="CSV va PDF formatlarida hisobotlarni yuklab oling."/>
    <div className="report-grid">{reports.map((report) => <article className="panel report-card" key={report.id}><div className="report-icon"><report.icon size={20}/></div><div className="report-copy"><h3>{report.title}</h3><p>{report.description}</p><span>{t("PDF va CSV formatlari")}</span></div><div className="report-actions">{report.id !== 'overview' && <button className="button button-secondary" onClick={() => download(report.id, 'csv')} disabled={!!busy}><FileSpreadsheet size={15}/>{busy === `${report.id}-csv` ? '...' : 'CSV'}</button>}<button className="button button-primary" onClick={() => download(report.id, 'pdf')} disabled={!!busy}><FileDown size={15}/>{busy === `${report.id}-pdf` ? '...' : 'PDF'}</button></div></article>)}</div>
    <div className="report-note"><FileSpreadsheet size={17}/><span>{t("Hisobotlar faqat sizning rolingizga ruxsat etilgan ma’lumotlarni o‘z ichiga oladi. PDF hisobotlar sahifalashni qo‘llab-quvvatlaydi.")}</span></div>
  </div>;
}
function AdminUsersPage({ users, pagination, onPageChange, query, onSearch, currentUser, onRefresh, notify }) {
  const emptyForm = { username: '', first_name: '', last_name: '', email: '', password: '', role: 'STUDENT' };
  const [form, setForm] = useState(emptyForm);
  const [editing, setEditing] = useState(null);
  const [editForm, setEditForm] = useState({ first_name: '', last_name: '', email: '', phone: '', role: 'STUDENT', is_active: true });
  const [busy, setBusy] = useState(false);
  const update = (key) => (event) => setForm((current) => ({ ...current, [key]: event.target.value }));
  const submit = async (event) => { event.preventDefault(); setBusy(true); try { await api('/api/v1/admin/users/create/', { method: 'POST', body: form }); setForm(emptyForm); notify('Foydalanuvchi yaratildi.'); onRefresh(); } catch (error) { notify(getError(error), 'error'); } finally { setBusy(false); } };
  const beginEdit = (item) => {
    setEditing(item.id);
    setEditForm({ first_name: item.first_name || '', last_name: item.last_name || '', email: item.email || '', phone: item.phone || '', role: item.role, is_active: item.is_active });
  };
  const saveEdit = async (event) => {
    event.preventDefault(); setBusy(true);
    try { await api(`/api/v1/admin/users/${editing}/update/`, { method: 'PATCH', body: editForm }); setEditing(null); notify('Foydalanuvchi ma’lumotlari yangilandi.'); onRefresh(); }
    catch (error) { notify(getError(error), 'error'); }
    finally { setBusy(false); }
  };
  const toggleActive = async (item) => {
    const next = !item.is_active;
    const confirmed = window.confirm(next ? `${item.full_name} hisobini faollashtirasizmi?` : `${item.full_name} hisobini faolsizlantirasizmi?`);
    if (!confirmed) return;
    try { await api(`/api/v1/admin/users/${item.id}/update/`, { method: 'PATCH', body: { is_active: next } }); notify(next ? 'Hisob faollashtirildi.' : 'Hisob faolsizlantirildi.'); onRefresh(); }
    catch (error) { notify(getError(error), 'error'); }
  };
  return <div className="page-stack"><PageHeader eyebrow="ADMINISTRATOR" title={t("Foydalanuvchilar")} description="O‘quvchilar, o‘qituvchilar va administrator hisoblarini boshqaring."/>
    <ListSearch value={query} onSearch={onSearch} placeholder="Ism, login yoki email qidirish..."/>
    <section className="panel form-panel"><div className="panel-heading"><div><h3><Plus size={17}/> {t("Foydalanuvchi qo‘shish")}</h3><p>{t("Yangi hisob va uning rolini belgilang.")}</p></div></div><form className="form-grid" onSubmit={submit}><Field label="Foydalanuvchi nomi" value={form.username} onChange={update('username')} required/><SelectField label="Rol" value={form.role} onChange={update('role')} options={Object.entries(roleLabels).map(([value, label]) => ({ value, label }))} required/><Field label="Ism" value={form.first_name} onChange={update('first_name')}/><Field label="Familiya" value={form.last_name} onChange={update('last_name')}/><Field label="Email" type="email" value={form.email} onChange={update('email')}/><Field label="Boshlang‘ich parol" type="password" value={form.password} onChange={update('password')} required/><div className="form-actions"><button className="button button-primary" disabled={busy}><Plus size={15}/> {t("Hisob yaratish")}</button></div></form></section>
    {editing !== null && <section className="panel form-panel edit-user-panel"><div className="panel-heading"><div><h3><Pencil size={17}/> {t("Foydalanuvchini tahrirlash")}</h3><p>@{users?.find((item) => item.id === editing)?.username}</p></div><button className="icon-button" onClick={() => setEditing(null)} aria-label={t("Yopish")}><X size={17}/></button></div><form className="form-grid" onSubmit={saveEdit}><Field label="Ism" value={editForm.first_name} onChange={(e) => setEditForm((v) => ({ ...v, first_name: e.target.value }))}/><Field label="Familiya" value={editForm.last_name} onChange={(e) => setEditForm((v) => ({ ...v, last_name: e.target.value }))}/><Field label="Email" type="email" value={editForm.email} onChange={(e) => setEditForm((v) => ({ ...v, email: e.target.value }))}/><Field label="Telefon" value={editForm.phone} onChange={(e) => setEditForm((v) => ({ ...v, phone: e.target.value }))}/><SelectField label="Rol" value={editForm.role} onChange={(e) => setEditForm((v) => ({ ...v, role: e.target.value }))} options={Object.entries(roleLabels).map(([value, label]) => ({ value, label }))}/><SelectField label="Hisob holati" value={editForm.is_active ? 'true' : 'false'} onChange={(e) => setEditForm((v) => ({ ...v, is_active: e.target.value === 'true' }))} options={[{ value: 'true', label: 'Faol' }, { value: 'false', label: 'Faol emas' }]}/><div className="form-actions"><button className="button button-secondary" type="button" onClick={() => setEditing(null)}>{t("Bekor qilish")}</button><button className="button button-primary" disabled={busy}><Check size={15}/> {t("Saqlash")}</button></div></form></section>}
    <section className="panel table-panel"><div className="panel-heading"><div><h3>{t("Platforma foydalanuvchilari")}</h3><p>{pagination?.count ?? users?.length ?? 0} ta hisob</p></div><span className="panel-heading-icon"><Users size={17}/></span></div>{users?.length ? <div className="table-wrap"><table><thead><tr><th>{t("Foydalanuvchi")}</th><th>{t("Login")}</th><th>{t("Email")}</th><th>{t("Rol")}</th><th>{t("Holat")}</th><th>{t("Amallar")}</th></tr></thead><tbody>{users.map((item) => <tr key={item.id}><td><div className="user-cell"><span className="avatar avatar-small">{initials(item)}</span><strong>{item.full_name}</strong></div></td><td>@{item.username}</td><td>{item.email || '—'}</td><td><span className="role-tag">{roleLabels[item.role]}</span></td><td><span className={cx('status-pill', item.is_active ? 'success' : 'danger')}><span/>{item.is_active ? 'Faol' : 'Faol emas'}</span></td><td><div className="user-actions"><button className="icon-button action-edit" onClick={() => beginEdit(item)} title={t("Tahrirlash")} disabled={item.is_superuser}><Pencil size={15}/></button><button className="icon-button" disabled={item.id === currentUser?.id || item.is_superuser} onClick={() => toggleActive(item)} title={item.is_active ? 'Faolsizlantirish' : 'Faollashtirish'}>{item.is_active ? <UserRoundX size={16}/> : <UserRoundCheck size={16}/>}</button></div></td></tr>)}</tbody></table></div> : <EmptyState icon={Users}/>}</section>
    <PaginationControls pagination={pagination} onChange={onPageChange}/>
  </div>;
}

function AdminGroupsPage({ groups, groupOptions, pagination, query, onSearch, onPageChange, users, onRefresh, notify }) {
  const [form, setForm] = useState({ name: '', code: '', description: '' });
  const [editing, setEditing] = useState(null);
  const [editForm, setEditForm] = useState({ name: '', code: '', description: '', is_active: true });
  const [membership, setMembership] = useState({ group: '', student: '' });
  const [busy, setBusy] = useState(false);
  const update = (key) => (event) => setForm((current) => ({ ...current, [key]: event.target.value }));
  const submit = async (event) => { event.preventDefault(); setBusy(true); try { await api('/api/v1/admin/groups/create/', { method: 'POST', body: form }); setForm({ name: '', code: '', description: '' }); notify('Guruh yaratildi.'); onRefresh(); } catch (error) { notify(getError(error), 'error'); } finally { setBusy(false); } };
  const addStudent = async (event) => { event.preventDefault(); try { await api('/api/v1/admin/group-memberships/create/', { method: 'POST', body: membership }); setMembership({ group: '', student: '' }); notify('O‘quvchi guruhga biriktirildi.'); onRefresh(); } catch (error) { notify(getError(error), 'error'); } };
  const students = (users || []).filter((item) => item.role === 'STUDENT' && item.is_active !== false);
  const beginEdit = (item) => { setEditing(item.id); setEditForm({ name: item.name, code: item.code, description: item.description || '', is_active: item.is_active }); };
  const saveEdit = async (event) => { event.preventDefault(); setBusy(true); try { await api(`/api/v1/admin/groups/${editing}/`, { method: 'PATCH', body: editForm }); setEditing(null); notify('Guruh ma’lumotlari saqlandi.'); onRefresh(); } catch (error) { notify(getError(error), 'error'); } finally { setBusy(false); } };
  const toggleArchive = async (item) => { const next = !item.is_active; if (!window.confirm(next ? `${item.name} guruhini qayta faollashtirasizmi?` : `${item.name} guruhini arxivlaysizmi? Akademik tarix saqlanadi.`)) return; try { await api(`/api/v1/admin/groups/${item.id}/`, { method: 'PATCH', body: { is_active: next } }); notify(next ? 'Guruh faollashtirildi.' : 'Guruh arxivlandi.'); onRefresh(); } catch (error) { notify(getError(error), 'error'); } };
  return <div className="page-stack"><PageHeader eyebrow="ADMINISTRATOR" title={t("Guruhlar")} description="O‘quv guruhlarini yaratish, tahrirlash va xavfsiz arxivlash."/>
    <section className="panel form-panel"><div className="panel-heading"><div><h3><Plus size={17}/> {t("Yangi guruh")}</h3><p>{t("Guruh nomi va yagona kodini belgilang.")}</p></div></div><form className="form-grid" onSubmit={submit}><Field label="Guruh nomi" value={form.name} onChange={update('name')} placeholder="Frontend Foundation" required/><Field label="Guruh kodi" value={form.code} onChange={update('code')} placeholder="FE-01" required/><div className="field-span"><TextAreaField label="Tavsif" value={form.description} onChange={update('description')} placeholder="Guruh haqida qisqacha..." rows={2}/></div><div className="form-actions"><button className="button button-primary" disabled={busy}><Plus size={15}/> {t("Guruh yaratish")}</button></div></form></section>
    <section className="panel form-panel"><div className="panel-heading"><div><h3><Users size={17}/> {t("O‘quvchini guruhga biriktirish")}</h3><p>{t("O‘quvchi tegishli fanlarni ko‘rishi uchun uni guruhga qo‘shing.")}</p></div></div><form className="form-grid" onSubmit={addStudent}><SelectField label="Guruh" value={membership.group} onChange={(e) => setMembership((v) => ({ ...v, group: e.target.value }))} options={(groupOptions || []).filter((item) => item.is_active).map((item) => ({ value: item.id, label: `${item.name} (${item.code})` }))} required/><SelectField label="O‘quvchi" value={membership.student} onChange={(e) => setMembership((v) => ({ ...v, student: e.target.value }))} options={students.map((item) => ({ value: item.id, label: item.full_name }))} required/><div className="form-actions"><button className="button button-secondary"><Users size={15}/> {t("Biriktirish")}</button></div></form></section>
    <ListSearch value={query} onSearch={onSearch} placeholder="Guruh nomi, kodi yoki tavsifi..."/>
    {editing !== null && <section className="panel form-panel"><div className="panel-heading"><div><h3><Pencil size={17}/> {t("Guruhni tahrirlash")}</h3></div><button type="button" className="icon-button" onClick={() => setEditing(null)} aria-label="Tahrirlashni yopish"><X size={17}/></button></div><form className="form-grid" onSubmit={saveEdit}><Field label="Guruh nomi" value={editForm.name} onChange={(e) => setEditForm((v) => ({ ...v, name: e.target.value }))} required/><Field label="Guruh kodi" value={editForm.code} onChange={(e) => setEditForm((v) => ({ ...v, code: e.target.value }))} required/><SelectField label="Holati" value={editForm.is_active ? 'true' : 'false'} onChange={(e) => setEditForm((v) => ({ ...v, is_active: e.target.value === 'true' }))} options={[{ value: 'true', label: 'Faol' }, { value: 'false', label: 'Arxivlangan' }]}/><div className="field-span"><TextAreaField label="Tavsif" value={editForm.description} onChange={(e) => setEditForm((v) => ({ ...v, description: e.target.value }))}/></div><div className="form-actions"><button type="button" className="button button-secondary" onClick={() => setEditing(null)}>{t("Bekor qilish")}</button><button className="button button-primary" disabled={busy}><Check size={15}/> {t("Saqlash")}</button></div></form></section>}
    <section className="panel table-panel"><div className="panel-heading"><div><h3>{t("O‘quv guruhlari")}</h3><p>{pagination?.count ?? groups?.length ?? 0} ta guruh</p></div></div>{groups?.length ? <div className="table-wrap"><table><thead><tr><th>{t("Guruh")}</th><th>{t("Kod")}</th><th>{t("O‘quvchilar")}</th><th>{t("O‘qituvchilar")}</th><th>{t("Holat")}</th><th>{t("Amallar")}</th></tr></thead><tbody>{groups.map((item) => <tr key={item.id}><td><strong>{item.name}</strong><span className="table-secondary">{item.description}</span></td><td>{item.code}</td><td>{item.students_count}</td><td>{item.teachers_count}</td><td><span className={cx('status-pill', item.is_active ? 'success' : 'warning')}><span/>{item.is_active ? 'Faol' : 'Arxivlangan'}</span></td><td><div className="user-actions"><button type="button" className="icon-button action-edit" onClick={() => beginEdit(item)} title={t("Tahrirlash")} aria-label={`${item.name} guruhini tahrirlash`}><Pencil size={15}/></button><button type="button" className="icon-button" onClick={() => toggleArchive(item)} title={item.is_active ? 'Arxivlash' : 'Faollashtirish'} aria-label={item.is_active ? `${item.name} guruhini arxivlash` : `${item.name} guruhini faollashtirish`}>{item.is_active ? <Archive size={15}/> : <RotateCcw size={15}/>}</button></div></td></tr>)}</tbody></table></div> : <EmptyState icon={School} title={t("Guruhlar topilmadi")}/>}</section>
    <PaginationControls pagination={pagination} onChange={onPageChange}/>
  </div>;
}
function AdminSubjectsPage({ subjects, pagination, query, onSearch, onPageChange, onRefresh, notify }) {
  const emptyForm = { name: '', code: '', description: '', color: '#2563eb' };
  const [form, setForm] = useState(emptyForm);
  const [editing, setEditing] = useState(null);
  const [editForm, setEditForm] = useState(emptyForm);
  const [busy, setBusy] = useState(false);
  const update = (key) => (event) => setForm((current) => ({ ...current, [key]: event.target.value }));
  const submit = async (event) => { event.preventDefault(); setBusy(true); try { await api('/api/v1/admin/subjects/create/', { method: 'POST', body: form }); setForm(emptyForm); notify('Fan yaratildi.'); onRefresh(); } catch (error) { notify(getError(error), 'error'); } finally { setBusy(false); } };
  const beginEdit = (item) => { setEditing(item.id); setEditForm({ name: item.name, code: item.code, description: item.description || '', color: item.color || '#2563eb' }); };
  const saveEdit = async (event) => { event.preventDefault(); setBusy(true); try { await api(`/api/v1/admin/subjects/${editing}/`, { method: 'PATCH', body: editForm }); setEditing(null); notify('Fan ma’lumotlari saqlandi.'); onRefresh(); } catch (error) { notify(getError(error), 'error'); } finally { setBusy(false); } };
  const remove = async (item) => { if (!window.confirm(`${item.name} fanini o‘chirasizmi? Ishlatilayotgan fanlar o‘chirilmaydi.`)) return; try { await api(`/api/v1/admin/subjects/${item.id}/`, { method: 'DELETE' }); notify('Fan o‘chirildi.'); onRefresh(); } catch (error) { notify(getError(error), 'error'); } };
  return <div className="page-stack"><PageHeader eyebrow="ADMINISTRATOR" title={t("Fanlar")} description="Ta’lim dasturidagi fanlarni yaratish va tahrirlash."/><section className="panel form-panel"><div className="panel-heading"><div><h3><Plus size={17}/> {t("Yangi fan")}</h3><p>{t("Fan nomi va kodini kiriting.")}</p></div></div><form className="form-grid" onSubmit={submit}><Field label="Fan nomi" value={form.name} onChange={update('name')} placeholder="Informatika" required/><Field label="Fan kodi" value={form.code} onChange={update('code')} placeholder="INFO" required/><label className="field"><span>{t("Fan rangi")}</span><input className="color-input" type="color" value={form.color} onChange={update('color')}/></label><div className="field-span"><TextAreaField label="Tavsif" value={form.description} onChange={update('description')} placeholder="Fan haqida..." rows={2}/></div><div className="form-actions"><button className="button button-primary" disabled={busy}><Plus size={15}/> {t("Fan yaratish")}</button></div></form></section>
    <ListSearch value={query} onSearch={onSearch} placeholder="Fan nomi, kodi yoki tavsifi..."/>
    {editing !== null && <section className="panel form-panel"><div className="panel-heading"><div><h3><Pencil size={17}/> {t("Fanni tahrirlash")}</h3></div><button type="button" className="icon-button" onClick={() => setEditing(null)} aria-label="Tahrirlashni yopish"><X size={17}/></button></div><form className="form-grid" onSubmit={saveEdit}><Field label="Fan nomi" value={editForm.name} onChange={(e) => setEditForm((v) => ({ ...v, name: e.target.value }))} required/><Field label="Fan kodi" value={editForm.code} onChange={(e) => setEditForm((v) => ({ ...v, code: e.target.value }))} required/><label className="field"><span>{t("Fan rangi")}</span><input className="color-input" type="color" value={editForm.color} onChange={(e) => setEditForm((v) => ({ ...v, color: e.target.value }))}/></label><div className="field-span"><TextAreaField label="Tavsif" value={editForm.description} onChange={(e) => setEditForm((v) => ({ ...v, description: e.target.value }))}/></div><div className="form-actions"><button type="button" className="button button-secondary" onClick={() => setEditing(null)}>{t("Bekor qilish")}</button><button className="button button-primary" disabled={busy}><Check size={15}/> {t("Saqlash")}</button></div></form></section>}
    <section className="panel table-panel"><div className="panel-heading"><div><h3>{t("Fanlar ro‘yxati")}</h3><p>{pagination?.count ?? subjects?.length ?? 0} ta fan</p></div></div>{subjects?.length ? <div className="table-wrap"><table><thead><tr><th>{t("Fan")}</th><th>{t("Kod")}</th><th>{t("Rang")}</th><th>{t("Amallar")}</th></tr></thead><tbody>{subjects.map((item) => <tr key={item.id}><td><strong>{item.name}</strong><span className="table-secondary">{item.description}</span></td><td>{item.code}</td><td><span className="subject-color" style={{ background: item.color, display: 'inline-block' }}/></td><td><div className="user-actions"><button type="button" className="icon-button action-edit" onClick={() => beginEdit(item)} title={t("Tahrirlash")} aria-label={`${item.name} fanini tahrirlash`}><Pencil size={15}/></button><button type="button" className="icon-button" onClick={() => remove(item)} title={t("O‘chirish")} aria-label={`${item.name} fanini o‘chirish`}><Trash2 size={15}/></button></div></td></tr>)}</tbody></table></div> : <EmptyState icon={BookOpen} title={t("Fanlar topilmadi")}/>}</section>
    <PaginationControls pagination={pagination} onChange={onPageChange}/>
  </div>;
}
function AdminTeachingPage({ groups, subjects, users, teachings, pagination, query, onSearch, onPageChange, onRefresh, notify }) {
  const [form, setForm] = useState({ group: '', subject: '', teacher: '' });
  const [busy, setBusy] = useState(false);
  const teachers = (users || []).filter((item) => item.role === 'TEACHER' && item.is_active !== false);
  const update = (key) => (event) => setForm((current) => ({ ...current, [key]: event.target.value }));
  const submit = async (event) => { event.preventDefault(); setBusy(true); try { await api('/api/v1/admin/teaching-assignments/create/', { method: 'POST', body: form }); setForm({ group: '', subject: '', teacher: '' }); notify('O‘qituvchi, guruh va fan biriktirildi.'); onRefresh(); } catch (error) { notify(getError(error), 'error'); } finally { setBusy(false); } };
  const remove = async (item) => { if (!window.confirm(`${item.group.name} · ${item.subject.name} biriktiruvini o‘chirasizmi? Bog‘langan dars/ishlar mavjud bo‘lsa, tizim bloklaydi.`)) return; try { await api(`/api/v1/admin/teaching-assignments/${item.id}/`, { method: 'DELETE' }); notify('Dars biriktiruvi o‘chirildi.'); onRefresh(); } catch (error) { notify(getError(error), 'error'); } };
  return <div className="page-stack"><PageHeader eyebrow="ADMINISTRATOR" title={t("Dars biriktiruvlari")} description="O‘qituvchilarni guruh va fanlarga biriktiring; foydalanilmayotgan biriktiruvlarni boshqaring."/><section className="panel form-panel"><div className="panel-heading"><div><h3><Plus size={17}/> {t("Yangi dars biriktiruvi")}</h3><p>{t("Bitta o‘qituvchi, guruh va fan o‘rtasida bog‘lanish yarating.")}</p></div></div><form className="form-grid" onSubmit={submit}><SelectField label="Guruh" value={form.group} onChange={update('group')} options={(groups || []).filter((x) => x.is_active).map((x) => ({ value: x.id, label: x.name }))} required/><SelectField label="Fan" value={form.subject} onChange={update('subject')} options={(subjects || []).map((x) => ({ value: x.id, label: x.name }))} required/><SelectField label="O‘qituvchi" value={form.teacher} onChange={update('teacher')} options={teachers.map((x) => ({ value: x.id, label: x.full_name }))} required/><div className="form-actions"><button className="button button-primary" disabled={busy}><Plus size={15}/> {t("Biriktirish")}</button></div></form></section>
    <ListSearch value={query} onSearch={onSearch} placeholder="Guruh, fan yoki o‘qituvchi qidirish..."/>
    {teachings?.length ? <section className="panel table-panel"><div className="panel-heading"><div><h3>{t("Dars biriktiruvlari")}</h3><p>{pagination?.count ?? teachings.length} ta biriktiruv</p></div></div><div className="table-wrap"><table><thead><tr><th>{t("Guruh")}</th><th>{t("Fan")}</th><th>{t("O‘qituvchi")}</th><th>{t("Amallar")}</th></tr></thead><tbody>{teachings.map((item) => <tr key={item.id}><td>{item.group.name}</td><td>{item.subject.name}</td><td>{item.teacher.name}</td><td><button type="button" className="icon-button" onClick={() => remove(item)} title={t("O‘chirish")} aria-label={`${item.group.name} ${item.subject.name} biriktiruvini o‘chirish`}><Trash2 size={15}/></button></td></tr>)}</tbody></table></div></section> : <EmptyState icon={BookOpen} title={t("Dars biriktiruvlari topilmadi")}/>}
    <PaginationControls pagination={pagination} onChange={onPageChange}/>
  </div>;
}

function AdminSchedulePage({ items, teachings, pagination, query, onSearch, onPageChange, onRefresh, notify }) {
  const emptyForm = { teaching_assignment: '', weekday: '0', start_time: '09:00', end_time: '10:20', room: '' };
  const [form, setForm] = useState(emptyForm);
  const [editing, setEditing] = useState(null);
  const [editForm, setEditForm] = useState(emptyForm);
  const [busy, setBusy] = useState(false);
  const days = ['Dushanba', 'Seshanba', 'Chorshanba', 'Payshanba', 'Juma', 'Shanba', 'Yakshanba'];
  const update = (key) => (event) => setForm((current) => ({ ...current, [key]: event.target.value }));
  const submit = async (event) => { event.preventDefault(); setBusy(true); try { await api('/api/v1/admin/schedule/create/', { method: 'POST', body: form }); setForm((current) => ({ ...current, teaching_assignment: '', room: '' })); notify('Dars jadvalga qo‘shildi.'); onRefresh(); } catch (error) { notify(getError(error), 'error'); } finally { setBusy(false); } };
  const beginEdit = (item) => { setEditing(item.id); setEditForm({ teaching_assignment: String(item.teaching.id), weekday: String(item.weekday), start_time: item.start_time, end_time: item.end_time, room: item.room || '' }); };
  const saveEdit = async (event) => { event.preventDefault(); setBusy(true); try { await api(`/api/v1/admin/schedule/${editing}/`, { method: 'PATCH', body: editForm }); setEditing(null); notify('Jadval yozuvi yangilandi.'); onRefresh(); } catch (error) { notify(getError(error), 'error'); } finally { setBusy(false); } };
  const remove = async (item) => { if (!window.confirm(`${item.weekday_label} ${item.start_time} darsini jadvaldan olib tashlaysizmi?`)) return; try { await api(`/api/v1/admin/schedule/${item.id}/`, { method: 'DELETE' }); notify('Jadval yozuvi o‘chirildi.'); onRefresh(); } catch (error) { notify(getError(error), 'error'); } };
  const teachingOptions = (teachings || []).map((item) => ({ value: item.id, label: `${item.group.name} · ${item.subject.name} (${item.teacher.name})` }));
  return <div className="page-stack"><PageHeader eyebrow="ADMINISTRATOR" title={t("Dars jadvali")} description="Haftalik mashg‘ulotlarni rejalashtiring, tahrirlang va olib tashlang."/>
    <section className="panel form-panel"><div className="panel-heading"><div><h3><Plus size={17}/> {t("Jadvalga dars qo‘shish")}</h3><p>{t("Tizim guruh, xona va o‘qituvchi vaqtlaridagi to‘qnashuvlarni tekshiradi.")}</p></div></div><form className="form-grid" onSubmit={submit}><SelectField label="Guruh va fan" value={form.teaching_assignment} onChange={update('teaching_assignment')} options={teachingOptions} required/><SelectField label="Hafta kuni" value={form.weekday} onChange={update('weekday')} options={days.map((label, value) => ({ value, label }))} required/><Field label="Boshlanish vaqti" type="time" value={form.start_time} onChange={update('start_time')} required/><Field label="Tugash vaqti" type="time" value={form.end_time} onChange={update('end_time')} required/><Field label="Xona" value={form.room} onChange={update('room')} placeholder="Masalan: 204"/><div className="form-actions"><button className="button button-primary" disabled={busy}><Plus size={15}/> {t("Jadvalga qo‘shish")}</button></div></form></section>
    <ListSearch value={query} onSearch={onSearch} placeholder="Guruh, fan, o‘qituvchi yoki xona..."/>
    {editing !== null && <section className="panel form-panel"><div className="panel-heading"><div><h3><Pencil size={17}/> {t("Jadval yozuvini tahrirlash")}</h3></div><button type="button" className="icon-button" onClick={() => setEditing(null)} aria-label="Tahrirlashni yopish"><X size={17}/></button></div><form className="form-grid" onSubmit={saveEdit}><SelectField label="Guruh va fan" value={editForm.teaching_assignment} onChange={(e) => setEditForm((v) => ({ ...v, teaching_assignment: e.target.value }))} options={teachingOptions} required/><SelectField label="Hafta kuni" value={editForm.weekday} onChange={(e) => setEditForm((v) => ({ ...v, weekday: e.target.value }))} options={days.map((label, value) => ({ value, label }))}/><Field label="Boshlanish vaqti" type="time" value={editForm.start_time} onChange={(e) => setEditForm((v) => ({ ...v, start_time: e.target.value }))} required/><Field label="Tugash vaqti" type="time" value={editForm.end_time} onChange={(e) => setEditForm((v) => ({ ...v, end_time: e.target.value }))} required/><Field label="Xona" value={editForm.room} onChange={(e) => setEditForm((v) => ({ ...v, room: e.target.value }))}/><div className="form-actions"><button type="button" className="button button-secondary" onClick={() => setEditing(null)}>{t("Bekor qilish")}</button><button className="button button-primary" disabled={busy}><Check size={15}/> {t("Saqlash")}</button></div></form></section>}
    {items?.length ? <div className="panel table-panel"><div className="panel-heading"><div><h3>{t("Haftalik jadval")}</h3><p>{pagination?.count ?? items.length} ta dars rejalashtirilgan</p></div></div><div className="table-wrap"><table><thead><tr><th>{t("Kun")}</th><th>{t("Vaqt")}</th><th>{t("Guruh")}</th><th>{t("Fan")}</th><th>{t("O‘qituvchi")}</th><th>{t("Xona")}</th><th>{t("Amallar")}</th></tr></thead><tbody>{items.map((item) => <tr key={item.id}><td><strong>{item.weekday_label}</strong></td><td>{item.start_time}–{item.end_time}</td><td>{item.teaching.group.name}</td><td>{item.teaching.subject.name}</td><td>{item.teaching.teacher.name}</td><td>{item.room || '—'}</td><td><div className="user-actions"><button type="button" className="icon-button action-edit" onClick={() => beginEdit(item)} title={t("Tahrirlash")} aria-label={`${item.weekday_label} darsini tahrirlash`}><Pencil size={15}/></button><button type="button" className="icon-button" onClick={() => remove(item)} title={t("O‘chirish")} aria-label={`${item.weekday_label} darsini o‘chirish`}><Trash2 size={15}/></button></div></td></tr>)}</tbody></table></div></div> : <EmptyState icon={CalendarDays} title={t("Jadval topilmadi")}/>}
    <PaginationControls pagination={pagination} onChange={onPageChange}/>
  </div>;
}
function AuditLogPage({ data, query, onSearch, onPageChange }) {
  const [draft, setDraft] = useState(query || '');
  const items = data?.items || [];
  const pagination = data?.pagination || {};
  useEffect(() => setDraft(query || ''), [query]);
  return <div className="page-stack">
    <PageHeader eyebrow="XAVFSIZLIK VA NAZORAT" title={t("Faoliyat tarixi")} description="Tizimdagi o‘zgartirish so‘rovlari, natijalari va ularning korrelyatsiya identifikatorlari."/>
    <section className="panel table-panel">
      <div className="panel-heading"><div><h3><History size={17}/> {t("Audit yozuvlari")}</h3><p>{pagination.count || 0} ta qayd · so‘rov mazmuni va parollar saqlanmaydi</p></div><span className="panel-heading-icon"><ShieldCheck size={17}/></span></div>
      <form className="audit-filter" onSubmit={(event) => { event.preventDefault(); onSearch(draft.trim()); }}>
        <label className="field"><span>{t("Foydalanuvchi yoki API manzili")}</span><input type="search" value={draft} onChange={(event) => setDraft(event.target.value)} placeholder="Masalan: teacher yoki /assignments/" maxLength={100}/></label>
        <button className="button button-primary" type="submit">{t("Qidirish")}</button>
        {query && <button className="button button-secondary" type="button" onClick={() => { setDraft(''); onSearch(''); }}>{t("Tozalash")}</button>}
      </form>
      {items.length ? <div className="table-wrap"><table><thead><tr><th>{t("Foydalanuvchi")}</th><th>{t("Amal")}</th><th>{t("Natija")}</th><th>{t("Vaqt")}</th><th>Request ID</th></tr></thead><tbody>{items.map((item) => <tr key={item.id}><td><strong>{item.actor}</strong>{item.username && <small className="audit-username">@{item.username}</small>}</td><td><span className="audit-method">{item.method}</span><small className="audit-path">{item.path}</small></td><td><span className={cx('status-pill', item.status_code < 400 ? 'success' : 'danger')}><span/>{item.status_code}</span></td><td>{formatDate(item.created_at, true)}</td><td><code title={item.request_id}>{item.request_id.slice(0, 8)}</code></td></tr>)}</tbody></table></div> : <EmptyState icon={History} title="Audit yozuvlari hali yo‘q" text="API orqali bajarilgan o‘zgartirishlar shu yerda qayd etiladi."/>}
      <div className="audit-pagination"><span>{pagination.pages ? `${pagination.page} / ${pagination.pages}-sahifa` : 'Sahifa mavjud emas'}</span><div className="audit-pagination-actions"><button className="button button-secondary" type="button" onClick={() => onPageChange(Math.max(1, (pagination.page || 1) - 1))} disabled={!pagination.has_previous}><ChevronLeft size={15}/> {t("Oldingi")}</button><button className="button button-secondary" type="button" onClick={() => onPageChange((pagination.page || 1) + 1)} disabled={!pagination.has_next}>{t("Keyingi")} <ChevronRight size={15}/></button></div></div>
    </section>
  </div>;
}


function AdminOperationsPage({ data, onRefresh }) {
  const checks = data?.checks || {};
  const uploads = data?.uploads || {};
  const statusTone = (value) => value === 'ok' ? 'success' : value === 'disabled' ? 'warning' : 'danger';
  const checksList = [
    { key: 'database', label: 'Ma’lumotlar bazasi', value: checks.database || '—' },
    { key: 'media_storage', label: 'Media saqlash', value: checks.media_storage?.status || '—' },
    { key: 'malware_scanner', label: 'ClamAV skaneri', value: checks.malware_scanner?.status || '—' },
    { key: 'backup_storage', label: 'Backup ombori', value: checks.backup_storage?.status || '—' },
  ];
  const formatBytes = (value) => {
    if (!Number.isFinite(value)) return '—';
    const units = ['B', 'KB', 'MB', 'GB', 'TB'];
    let amount = value, index = 0;
    while (amount >= 1024 && index < units.length - 1) { amount /= 1024; index += 1; }
    return `${amount.toFixed(index > 1 ? 1 : 0)} ${units[index]}`;
  };
  return <div className="page-stack">
    <PageHeader eyebrow="OPERATSION NAZORAT" title={t("Tizim holati")} description="Ma’lumotlar bazasi, fayl ombori, antivirus va tekshiruv navbatining joriy ko‘rinishi."/>
    <section className="panel table-panel">
      <div className="panel-heading"><div><h3><Activity size={17}/> {t("Xizmatlar holati")}</h3><p>Umumiy holat: <strong>{data?.status === 'healthy' ? 'Barqaror' : 'E’tibor talab qiladi'}</strong></p></div><button className="button button-secondary" type="button" onClick={onRefresh}>{t("Yangilash")} <Activity size={15}/></button></div>
      <div className="simple-card-grid">{checksList.map((item) => <article className="panel simple-card" key={item.key}><div className="simple-card-icon"><ShieldCheck size={18}/></div><div><h3>{item.label}</h3><span className={cx('status-pill', statusTone(item.value))}><span/>{item.value}</span></div></article>)}</div>
    </section>
    <section className="panel table-panel"><div className="panel-heading"><div><h3><FolderOpen size={17}/> Fayllar va karantin</h3><p>Faqat ClamAV tasdiqlagan fayllar yuklab olinishi mumkin.</p></div></div>
      <div className="simple-card-grid">
        {['pending', 'error', 'infected', 'clean'].map((key) => <article className="panel simple-card" key={key}><div className="simple-card-icon"><FileText size={18}/></div><div><h3>{{pending:'Kutilmoqda',error:'Tekshiruv xatosi',infected:'Zararli',clean:'Xavfsiz'}[key]}</h3><span>{uploads[key] ?? 0} ta fayl</span></div></article>)}
      </div>
      <p className="muted-copy">Media diskida bo‘sh joy: {formatBytes(checks.media_storage?.free_bytes)} / {formatBytes(checks.media_storage?.total_bytes)}</p>
      <p className="muted-copy">Backup omborida bo‘sh joy: {formatBytes(checks.backup_storage?.free_bytes)} / {formatBytes(checks.backup_storage?.total_bytes)} · Oxirgi backup: {Number.isFinite(checks.backup_storage?.latest_backup_age_hours) ? `${checks.backup_storage.latest_backup_age_hours} soat oldin` : 'mavjud emas'}</p>
    </section>
    <section className="panel table-panel"><div className="panel-heading"><div><h3><ShieldCheck size={17}/> {t("Oxirgi 24 soat")}</h3><p>Audit jurnaliga yozilgan o‘zgartirish so‘rovlari; GET so‘rovlari bu hisobga kirmaydi.</p></div></div>
      <div className="simple-card-grid"><article className="panel simple-card"><div><h3>O‘zgartirish so‘rovlari</h3><strong>{data?.mutating_api_last_24h?.total ?? 0}</strong></div></article><article className="panel simple-card"><div><h3>HTTP 5xx</h3><strong>{data?.mutating_api_last_24h?.http_5xx ?? 0}</strong></div></article><article className="panel simple-card"><div><h3>{t("Faol ogohlantirishlar")}</h3><strong>{data?.active_alerts?.length ?? 0}</strong></div></article></div>
      {data?.active_alerts?.length ? <div className="table-wrap"><table><thead><tr><th>{t("Ogohlantirish")}</th><th>{t("Ketma-ket xato")}</th><th>{t("Oxirgi aniqlanish")}</th></tr></thead><tbody>{data.active_alerts.map((item) => <tr key={item.key}><td>{item.details?.message || item.key}</td><td>{item.consecutive_failures}</td><td>{formatDate(item.last_seen_at, true)}</td></tr>)}</tbody></table></div> : <EmptyState icon={CheckCircle2} title="Faol ogohlantirishlar yo‘q" text="Rejalashtirilgan monitoring bu holatni muntazam tekshiradi."/>}
    </section>
  </div>;
}

function Toast({ toast, onClose }) {
  if (!toast) return null;
  return <div className={cx('toast', toast.type === 'error' && 'toast-error')} role={toast.type === 'error' ? 'alert' : 'status'} aria-live={toast.type === 'error' ? 'assertive' : 'polite'}><span aria-hidden="true">{toast.type === 'error' ? '!' : <Check size={15}/>}</span><span className="toast-message">{toast.message}</span><button type="button" onClick={onClose} aria-label={t("Xabarni yopish")}><X size={15}/></button></div>;
}

const navByRole = {
  STUDENT: [
    { id: 'dashboard', label: 'Umumiy ko‘rinish', icon: LayoutDashboard, group: 'ASOSIY' },
    { id: 'courses', label: 'Mening fanlarim', icon: BookOpen },
    { id: 'assignments', label: 'Vazifalar', icon: ClipboardList, count: true },
    { id: 'grades', label: 'Baholarim', icon: Award },
    { id: 'attendance', label: 'Davomatim', icon: ClipboardCheck },
    { id: 'schedule', label: 'Dars jadvali', icon: CalendarDays, group: 'O‘QUV JARAYONI' },
    { id: 'materials', label: 'Materiallar', icon: FolderOpen },
    { id: 'announcements', label: 'E’lonlar', icon: Bell },
    { id: 'notifications', label: 'Bildirishnomalar', icon: BellRing, group: 'XABARLAR' },
    { id: 'reports', label: 'Hisobotlar', icon: FileSpreadsheet },
    { id: 'profile', label: 'Mening profilim', icon: UserRound, group: 'SOZLAMALAR' },
  ],
  TEACHER: [
    { id: 'dashboard', label: 'Umumiy ko‘rinish', icon: LayoutDashboard, group: 'ASOSIY' },
    { id: 'courses', label: 'Mening guruhlarim', icon: BookOpen },
    { id: 'assignments', label: 'Topshiriqlar', icon: ClipboardList },
    { id: 'submissions', label: 'Ishlarni tekshirish', icon: CheckCircle2, group: 'O‘QUV JARAYONI' },
    { id: 'attendance', label: 'Davomat', icon: ClipboardCheck },
    { id: 'schedule', label: 'Dars jadvali', icon: CalendarDays },
    { id: 'materials', label: 'Materiallar', icon: FolderOpen },
    { id: 'announcements', label: 'E’lonlar', icon: Bell },
    { id: 'notifications', label: 'Bildirishnomalar', icon: BellRing, group: 'XABARLAR' },
    { id: 'reports', label: 'Hisobotlar', icon: FileSpreadsheet },
    { id: 'profile', label: 'Mening profilim', icon: UserRound, group: 'SOZLAMALAR' },
  ],
  ADMIN: [
    { id: 'dashboard', label: 'Umumiy ko‘rinish', icon: LayoutDashboard, group: 'ASOSIY' },
    { id: 'analytics', label: 'Analitika', icon: BarChart3, group: 'BOSHQARUV' },
    { id: 'audit', label: 'Faoliyat tarixi', icon: History },
    { id: 'operations', label: 'Tizim holati', icon: Activity },
    { id: 'users', label: 'Foydalanuvchilar', icon: Users, group: 'BOSHQARUV' },
    { id: 'groups', label: 'Guruhlar', icon: School },
    { id: 'subjects', label: 'Fanlar', icon: BookOpen },
    { id: 'teachings', label: 'Dars biriktiruvlari', icon: GraduationCap },
    { id: 'admin_schedule', label: 'Dars jadvali', icon: CalendarDays },
    { id: 'announcements', label: 'E’lonlar', icon: Bell },
    { id: 'attendance', label: 'Davomat', icon: ClipboardCheck, group: 'O‘QUV JARAYONI' },
    { id: 'notifications', label: 'Bildirishnomalar', icon: BellRing },
    { id: 'reports', label: 'Hisobotlar', icon: FileSpreadsheet },
    { id: 'profile', label: 'Mening profilim', icon: UserRound, group: 'SOZLAMALAR' },
  ],
};

const pageLabels = {
  dashboard: 'Umumiy ko‘rinish', courses: 'Mening fanlarim', assignments: 'Vazifalar', grades: 'Baholarim',
  schedule: 'Dars jadvali', materials: 'Materiallar', announcements: 'E’lonlar', submissions: 'Ishlarni tekshirish',
  users: 'Foydalanuvchilar', groups: 'Guruhlar', subjects: 'Fanlar', teachings: 'Dars biriktiruvlari', admin_schedule: 'Dars jadvali',
  attendance: 'Davomat', notifications: 'Bildirishnomalar', reports: 'Hisobotlar',
  analytics: 'Analitika', audit: 'Faoliyat tarixi', operations: 'Tizim holati', profile: 'Mening profilim',
};

export default function App() {
  const [session, setSession] = useState(null);
  const [resetPayload, setResetPayload] = useState(() => passwordResetFromHash());
  const [booting, setBooting] = useState(true);
  const [authBusy, setAuthBusy] = useState(false);
  const [authError, setAuthError] = useState('');
  const [active, setActive] = useState('dashboard');
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [toast, setToast] = useState(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const [pageData, setPageData] = useState({});
  const [pageLoading, setPageLoading] = useState(false);
  const [auditPage, setAuditPage] = useState(1);
  const [auditQuery, setAuditQuery] = useState('');
  const [listPages, setListPages] = useState({
    assignments: 1, submissions: 1, grades: 1, materials: 1, announcements: 1, users: 1, notifications: 1, attendance: 1, groups: 1, subjects: 1, teachings: 1, admin_schedule: 1,
  });
  const [listQueries, setListQueries] = useState({
    assignments: '', submissions: '', materials: '', announcements: '', users: '', groups: '', subjects: '', teachings: '', admin_schedule: '',
  });
  const loadSequence = useRef(0);

  const notify = useCallback((message, type = 'success') => {
    setToast({ message, type });
    window.clearTimeout(notify.timer);
    notify.timer = window.setTimeout(() => setToast(null), 3800);
  }, []);

  useEffect(() => {
    initializeSession().then((result) => setSession(!resetPayload && result.authenticated ? result.user : null)).catch(() => setSession(null)).finally(() => setBooting(false));
  }, []);

  const loginHandler = async (values) => {
    setAuthBusy(true); setAuthError('');
    try { const result = await api('/api/v1/auth/login/', { method: 'POST', body: values }); setSession(result.user); setActive('dashboard'); }
    catch (error) { setAuthError(getError(error)); }
    finally { setAuthBusy(false); }
  };
  const registerHandler = async (values) => {
    setAuthBusy(true); setAuthError('');
    try { const result = await api('/api/v1/auth/register/', { method: 'POST', body: values }); setSession(result.user); setActive('dashboard'); }
    catch (error) { setAuthError(getError(error)); }
    finally { setAuthBusy(false); }
  };
  const forgotPasswordHandler = async (values) => {
    setAuthBusy(true); setAuthError('');
    try { return await api('/api/v1/auth/password-reset/', { method: 'POST', body: values }); }
    catch (error) { setAuthError(getError(error)); return null; }
    finally { setAuthBusy(false); }
  };
  const resetPasswordHandler = async (values) => {
    setAuthBusy(true); setAuthError('');
    try {
      const result = await api('/api/v1/auth/password-reset/confirm/', { method: 'POST', body: values });
      setResetPayload(null);
      window.history.replaceState(null, '', window.location.pathname + window.location.search);
      return result;
    } catch (error) { setAuthError(getError(error)); return null; }
    finally { setAuthBusy(false); }
  };
  const logoutHandler = async () => {
    loadSequence.current += 1;
    try { await api('/api/v1/auth/logout/', { method: 'POST' }); } catch { /* local session still clears */ }
    setSession(null); setPageData({}); setActive('dashboard');
  };

  const loadActive = useCallback(async () => {
    if (!session) return;
    const requestId = ++loadSequence.current;
    setPageLoading(true);
    const userRole = session.role;
    try {
      let result;
      if (['topics', 'calendar', 'progress', 'preferences'].includes(active)) result = {};
      else if (active === 'dashboard') result = await api('/api/v1/dashboard/');
      else if (active === 'analytics') result = await api('/api/v1/analytics/');
      else if (active === 'audit') result = await api(`/api/v1/admin/audit-events/?page=${auditPage}&page_size=25&q=${encodeURIComponent(auditQuery)}`);
      else if (active === 'operations') result = await api('/api/v1/admin/operations/');
      else if (active === 'profile') result = await api('/api/v1/profile/');
      else if (active === 'courses') result = await api('/api/v1/courses/');
      else if (active === 'assignments') {
        const tasks = await api(`/api/v1/assignments/?page=${listPages.assignments}&page_size=25&q=${encodeURIComponent(listQueries.assignments)}`);
        if (userRole === 'STUDENT') result = tasks;
        else { const courses = await api('/api/v1/courses/'); result = { ...tasks, courses }; }
      } else if (active === 'grades') result = await api(`/api/v1/grades/?page=${listPages.grades}&page_size=25`);
      else if (active === 'schedule') result = await api('/api/v1/schedule/');
      else if (active === 'materials') {
        const materials = await api(`/api/v1/materials/?page=${listPages.materials}&page_size=25&q=${encodeURIComponent(listQueries.materials)}`);
        const courses = ['TEACHER', 'ADMIN'].includes(userRole) ? await api('/api/v1/courses/') : [];
        result = { ...materials, courses };
      }
      else if (active === 'announcements') {
        const announcements = await api(`/api/v1/announcements/?page=${listPages.announcements}&page_size=25&q=${encodeURIComponent(listQueries.announcements)}`);
        const courses = ['TEACHER', 'ADMIN'].includes(userRole) ? await api('/api/v1/courses/') : [];
        result = { ...announcements, courses };
      } else if (active === 'attendance') {
        const attendanceQuery = userRole === 'STUDENT' ? `?page=${listPages.attendance}&page_size=25` : '';
        result = await api(`/api/v1/attendance/${attendanceQuery}`);
      }
      else if (active === 'notifications') result = await api(`/api/v1/notifications/?page=${listPages.notifications}&page_size=25`);
      else if (active === 'reports') result = {};
      else if (active === 'submissions') result = await api(`/api/v1/teacher/submissions/?page=${listPages.submissions}&page_size=25&q=${encodeURIComponent(listQueries.submissions)}`);
      else if (active === 'users') result = await api(`/api/v1/admin/users/?page=${listPages.users}&page_size=25&q=${encodeURIComponent(listQueries.users)}`);
      else if (active === 'groups') {
        const [groupPage, groupOptions, usersPage] = await Promise.all([
          api(`/api/v1/admin/groups/?page=${listPages.groups}&page_size=25&q=${encodeURIComponent(listQueries.groups)}`),
          api('/api/v1/admin/groups/?page=1&page_size=100&active=true'),
          api('/api/v1/admin/users/?page=1&page_size=100&role=STUDENT&active=true'),
        ]);
        result = { groups: groupPage.items, pagination: groupPage.pagination, groupOptions: groupOptions.items, users: usersPage.items };
      } else if (active === 'subjects') {
        result = await api(`/api/v1/admin/subjects/?page=${listPages.subjects}&page_size=25&q=${encodeURIComponent(listQueries.subjects)}`);
      } else if (active === 'teachings') {
        const [groupsPage, subjectsPage, usersPage, teachingPage] = await Promise.all([
          api('/api/v1/admin/groups/?page=1&page_size=100&active=true'),
          api('/api/v1/admin/subjects/?page=1&page_size=100'),
          api('/api/v1/admin/users/?page=1&page_size=100&role=TEACHER'),
          api(`/api/v1/admin/teaching-assignments/?page=${listPages.teachings}&page_size=25&q=${encodeURIComponent(listQueries.teachings)}`),
        ]);
        result = { groups: groupsPage.items, subjects: subjectsPage.items, users: usersPage.items, teachings: teachingPage.items, pagination: teachingPage.pagination };
      } else if (active === 'admin_schedule') {
        const [schedulePage, teachingsPage] = await Promise.all([
          api(`/api/v1/admin/schedule/?page=${listPages.admin_schedule}&page_size=25&q=${encodeURIComponent(listQueries.admin_schedule)}`),
          api('/api/v1/admin/teaching-assignments/?page=1&page_size=100'),
        ]);
        result = { items: schedulePage.items, pagination: schedulePage.pagination, teachings: teachingsPage.items };
      }
      if (requestId === loadSequence.current) setPageData((current) => ({ ...current, [active]: result }));
    } catch (error) {
      if (requestId === loadSequence.current) {
        notify(getError(error), 'error');
        if (error.status === 401) setSession(null);
      }
    } finally {
      if (requestId === loadSequence.current) setPageLoading(false);
    }
  }, [active, session, refreshKey, auditPage, auditQuery, listPages, listQueries, notify]);

  useEffect(() => { if (session) loadActive(); }, [session, loadActive]);

  const navigate = (page) => { setActive(page); setSidebarOpen(false); };
  const refresh = () => setRefreshKey((value) => value + 1);
  const searchList = (key, query) => {
    setListQueries((value) => ({ ...value, [key]: query }));
    setListPages((value) => ({ ...value, [key]: 1 }));
  };

  if (booting) return <div className="boot-screen"><Brand/><span className="spinner spinner-dark"/><p>EduTrack yuklanmoqda...</p></div>;
  if (!session) return <><div className="auth-appearance"><AppearanceControls/></div><LoginScreen onLogin={loginHandler} onRegister={registerHandler} onForgotPassword={forgotPasswordHandler} onResetPassword={resetPasswordHandler} busy={authBusy} error={authError} resetPayload={resetPayload}/><Toast toast={toast} onClose={() => setToast(null)}/></>;

  const navigation = [
    ...(navByRole[session.role] || navByRole.STUDENT).filter(item => item.id !== 'profile'),
    { id: 'topics', label: 'Mavzular va testlar', icon: BookMarked },
    { id: 'calendar', label: 'Kalendar', icon: CalendarDays },
    ...(session.role === 'STUDENT' ? [{ id: 'progress', label: 'Rivojlanish', icon: TrendingUp }] : []),
    { id: 'preferences', label: 'Bildirishnoma sozlamalari', icon: Bell },
    { id: 'profile', label: 'Mening profilim', icon: UserRound, group: 'SOZLAMALAR' },
  ];
  const currentData = pageData[active];
  return <div className="app-shell">
    <a className="skip-link" href="#main-content">{t("Asosiy kontentga o‘tish")}</a>
    {sidebarOpen && <button className="sidebar-scrim" onClick={() => setSidebarOpen(false)} aria-label={t("Menyuni yopish")}/>}
    <aside id="edutrack-sidebar" className={cx('sidebar', sidebarOpen && 'sidebar-open')} aria-label="EduTrack yon paneli">
      <div className="sidebar-top"><Brand/><button type="button" className="icon-button sidebar-close" onClick={() => setSidebarOpen(false)} aria-label={t("Menyuni yopish")}><X size={18}/></button></div>
      <div className="workspace-chip"><div className="workspace-icon"><School size={16}/></div><div><strong>EduTrack Academy</strong><span>{t("Ta’lim boshqaruvi")}</span></div><ChevronDown size={15}/></div>
      <nav className="side-nav" aria-label={t("Asosiy navigatsiya")}>{navigation.map((item) => <div key={item.id}>{item.group && <div className="nav-section-label">{t(item.group)}</div>}<button type="button" className={cx('nav-link', active === item.id && 'active')} onClick={() => navigate(item.id)} aria-current={active === item.id ? 'page' : undefined}><item.icon size={18} strokeWidth={1.9} aria-hidden="true"/><span>{t(item.label)}</span>{item.count && <b className="nav-count">{(pageData.assignments?.items || []).filter((x) => !x.submission).length || ''}</b>}</button></div>)}</nav>
      <div className="sidebar-bottom"><button className="nav-link muted-link" onClick={() => notify('Yordam bo‘limi keyingi versiyada qo‘shiladi.', 'error')}><CircleHelp size={18}/><span>{t("Yordam markazi")}</span></button><div className="sidebar-user"><div className="avatar">{initials(session)}</div><div className="sidebar-user-info"><strong>{session.full_name}</strong><span>{t(roleLabels[session.role])}</span></div><button type="button" className="icon-button user-logout" onClick={logoutHandler} title={t("Chiqish")} aria-label={t("Tizimdan chiqish")}><LogOut size={17}/></button></div></div>
    </aside>
    <main className="main-area" id="main-content" tabIndex={-1}>
      <header className="topbar"><div className="topbar-left"><button type="button" className="icon-button mobile-menu" onClick={() => setSidebarOpen(true)} aria-label={t("Menyuni ochish")} aria-expanded={sidebarOpen} aria-controls="edutrack-sidebar"><Menu size={19}/></button><div className="breadcrumb"><span>EduTrack</span><b>/</b><strong>{t(pageLabels[active] || active)}</strong></div></div><div className="topbar-right"><AppearanceControls/><div className="topbar-date"><CalendarCheck size={15}/>{new Intl.DateTimeFormat('uz-UZ', { weekday: 'short', day: '2-digit', month: 'long' }).format(new Date())}</div><button type="button" className="icon-button notification-button" onClick={() => navigate('notifications')} title={t("Bildirishnomalar")} aria-label={t("Bildirishnomalarni ochish")}><Bell size={18}/>{(pageData.notifications?.unread_count || pageData.dashboard?.unread_notifications || 0) > 0 && <i/>}</button><button type="button" className="topbar-profile profile-trigger" onClick={() => navigate('profile')} title={t("Profilni ochish")} aria-label={t("Profilni ochish")}><div className="avatar avatar-small">{initials(session)}</div><span>{session.first_name || session.username}</span></button></div></header>
      <div className="page-container">
        {pageLoading && <div className={cx('loading-panel', currentData && 'loading-panel-inline')} role="status" aria-live="polite"><span className="spinner spinner-dark"/><span>{currentData ? 'Ma’lumotlar yangilanmoqda...' : 'Ma’lumotlar yuklanmoqda...'}</span></div>}
        {active === 'topics' && <TopicPage user={session} notify={notify}/>}
        {active === 'calendar' && <CalendarPage/>}
        {active === 'progress' && <ProgressPage notify={notify}/>}
        {active === 'preferences' && <PreferencesPage notify={notify}/>}
        {active === 'dashboard' && <DashboardPage user={session} data={currentData} navigate={navigate}/>}
        {active === 'analytics' && <AdminAnalyticsPage data={currentData}/>}
        {active === 'audit' && <AuditLogPage data={currentData} query={auditQuery} onSearch={(value) => { setAuditPage(1); setAuditQuery(value); }} onPageChange={setAuditPage}/>}
        {active === 'operations' && <AdminOperationsPage data={currentData} onRefresh={refresh}/>}
        {active === 'profile' && <ProfilePage data={currentData} onSessionUpdate={setSession} notify={notify}/>} 
        {active === 'courses' && <CoursesPage data={currentData}/>}
        {active === 'assignments' && <AssignmentsPage user={session} items={currentData?.items || (Array.isArray(currentData) ? currentData : [])} courses={currentData?.courses} pagination={currentData?.pagination} onPageChange={(page) => setListPages((value) => ({ ...value, assignments: page }))} query={listQueries.assignments} onSearch={(query) => searchList('assignments', query)} onRefresh={refresh} notify={notify}/>}
        {active === 'grades' && <GradesPage data={currentData} onPageChange={(page) => setListPages((value) => ({ ...value, grades: page }))}/>}
        {active === 'schedule' && <SchedulePage items={currentData}/>}
        {active === 'materials' && <MaterialsPage items={currentData?.items} pagination={currentData?.pagination} onPageChange={(page) => setListPages((value) => ({ ...value, materials: page }))} query={listQueries.materials} onSearch={(query) => searchList('materials', query)} user={session} courses={currentData?.courses} onRefresh={refresh} notify={notify}/>}
        {active === 'announcements' && <AnnouncementsPage items={currentData?.items} pagination={currentData?.pagination} onPageChange={(page) => setListPages((value) => ({ ...value, announcements: page }))} query={listQueries.announcements} onSearch={(query) => searchList('announcements', query)} user={session} courses={currentData?.courses} onRefresh={refresh} notify={notify}/>}
        {active === 'submissions' && <SubmissionsPage items={currentData?.items} pagination={currentData?.pagination} onPageChange={(page) => setListPages((value) => ({ ...value, submissions: page }))} query={listQueries.submissions} onSearch={(query) => searchList('submissions', query)} onRefresh={refresh} notify={notify}/>}
        {active === 'users' && <AdminUsersPage users={currentData?.items} pagination={currentData?.pagination} onPageChange={(page) => setListPages((value) => ({ ...value, users: page }))} query={listQueries.users} onSearch={(query) => searchList('users', query)} currentUser={session} onRefresh={refresh} notify={notify}/>}
        {active === 'groups' && <AdminGroupsPage groups={currentData?.groups} groupOptions={currentData?.groupOptions} pagination={currentData?.pagination} query={listQueries.groups} onSearch={(query) => searchList('groups', query)} onPageChange={(page) => setListPages((value) => ({ ...value, groups: page }))} users={currentData?.users} onRefresh={refresh} notify={notify}/>}
        {active === 'subjects' && <AdminSubjectsPage subjects={currentData?.items} pagination={currentData?.pagination} query={listQueries.subjects} onSearch={(query) => searchList('subjects', query)} onPageChange={(page) => setListPages((value) => ({ ...value, subjects: page }))} onRefresh={refresh} notify={notify}/>}
        {active === 'teachings' && <AdminTeachingPage {...currentData} query={listQueries.teachings} onSearch={(query) => searchList('teachings', query)} onPageChange={(page) => setListPages((value) => ({ ...value, teachings: page }))} onRefresh={refresh} notify={notify}/>}
        {active === 'admin_schedule' && <AdminSchedulePage {...currentData} query={listQueries.admin_schedule} onSearch={(query) => searchList('admin_schedule', query)} onPageChange={(page) => setListPages((value) => ({ ...value, admin_schedule: page }))} onRefresh={refresh} notify={notify}/>}
        {active === 'attendance' && <AttendancePage data={currentData} user={session} pagination={currentData?.pagination} onPageChange={(page) => setListPages((value) => ({ ...value, attendance: page }))} onRefresh={refresh} notify={notify}/>}
        {active === 'notifications' && <NotificationsPage data={currentData} pagination={currentData?.pagination} onPageChange={(page) => setListPages((value) => ({ ...value, notifications: page }))} onRefresh={refresh} notify={notify}/>}
        {active === 'reports' && <ReportsPage user={session} notify={notify}/>}
        <footer className="page-footer"><span>© {new Date().getFullYear()} EduTrack</span><span>{t("Ta’limni boshqarishning sodda yo‘li")}</span></footer>
      </div>
    </main>
    <Toast toast={toast} onClose={() => setToast(null)}/>
  </div>;
}
