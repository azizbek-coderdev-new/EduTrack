import legacy from './legacy-translations.json';
import ui from './ui-translations.json';

const translations = {
  'Kurs mavzulari va testlar': ['Course topics and quizzes', 'Темы и тесты курса'],
  'Mavzularni o‘rganing va bilimlaringizni sinang.': ['Explore topics and test your knowledge.', 'Изучайте темы и проверяйте знания.'],
  'Yangi mavzu': ['New topic', 'Новая тема'], 'Guruh va fan': ['Group and subject', 'Группа и предмет'],
  'Tanlang': ['Select', 'Выберите'], 'Mavzu nomi': ['Topic title', 'Название темы'],
  'Tartib raqami': ['Position', 'Порядок'], 'Tavsif': ['Description', 'Описание'],
  'Mavzu yaratish': ['Create topic', 'Создать тему'], 'Test konstruktori': ['Quiz builder', 'Конструктор тестов'],
  'Mavzu': ['Topic', 'Тема'], 'Test nomi': ['Quiz title', 'Название теста'], 'Savol': ['Question', 'Вопрос'],
  'Savol matni': ['Question text', 'Текст вопроса'], 'Javob': ['Answer', 'Ответ'],
  'To‘g‘ri javob': ['Correct answer', 'Правильный ответ'], 'Javob qo‘shish': ['Add option', 'Добавить вариант'],
  'Savolni olib tashlash': ['Remove question', 'Удалить вопрос'], 'Savol qo‘shish': ['Add question', 'Добавить вопрос'],
  'Testni e’lon qilish': ['Publish quiz', 'Опубликовать тест'], 'Testni yakunlash': ['Submit quiz', 'Завершить тест'],
  'Natija': ['Result', 'Результат'], 'Saqlandi': ['Saved', 'Сохранено'], 'Izohlar': ['Comments', 'Комментарии'],
  'Izoh yozish': ['Write a comment', 'Написать комментарий'], 'Yuborish': ['Send', 'Отправить'],
  'Rivojlanish': ['Progress', 'Прогресс'], 'Fanlar bo‘yicha individual natijalaringiz.': ['Your progress by subject.', 'Ваши результаты по предметам.'],
  'Baholangan ishlar': ['Graded work', 'Оценённые работы'], 'Sertifikatni yuklash': ['Download certificate', 'Скачать сертификат'],
  'Kalendar': ['Calendar', 'Календарь'], 'Haftalik darslar va topshiriq muddatlari.': ['Weekly lessons and deadlines.', 'Уроки и сроки на неделю.'],
  'Oldingi': ['Previous', 'Назад'], 'Bugun': ['Today', 'Сегодня'], 'Keyingi': ['Next', 'Далее'],
  'Topshirish muddati': ['Deadline', 'Срок сдачи'], 'Bildirishnoma sozlamalari': ['Notification settings', 'Настройки уведомлений'],
  'Xabar olish kanallarini tanlang.': ['Choose notification channels.', 'Выберите каналы уведомлений.'],
  'Saqlash': ['Save', 'Сохранить'], 'Xatolik yuz berdi': ['An error occurred', 'Произошла ошибка'],
  'Hozircha ma’lumot yo‘q': ['No data yet', 'Пока нет данных'],
  'Umumiy ko‘rinish': ['Overview', 'Обзор'], 'Mening fanlarim': ['My subjects', 'Мои предметы'],
  'Mening guruhlarim': ['My groups', 'Мои группы'], 'Vazifalar': ['Assignments', 'Задания'],
  'Topshiriqlar': ['Assignments', 'Задания'], 'Baholarim': ['My grades', 'Мои оценки'],
  'Davomatim': ['My attendance', 'Моя посещаемость'], 'Davomat': ['Attendance', 'Посещаемость'],
  'Dars jadvali': ['Schedule', 'Расписание'], 'Materiallar': ['Materials', 'Материалы'],
  'E’lonlar': ['Announcements', 'Объявления'], 'Bildirishnomalar': ['Notifications', 'Уведомления'],
  'Hisobotlar': ['Reports', 'Отчёты'], 'Mening profilim': ['My profile', 'Мой профиль'],
  'Ishlarni tekshirish': ['Review submissions', 'Проверка работ'], 'Analitika': ['Analytics', 'Аналитика'],
  'Faoliyat tarixi': ['Activity history', 'История действий'], 'Tizim holati': ['System status', 'Состояние системы'],
  'Foydalanuvchilar': ['Users', 'Пользователи'], 'Guruhlar': ['Groups', 'Группы'],
  'Fanlar': ['Subjects', 'Предметы'], 'Dars biriktiruvlari': ['Teaching assignments', 'Назначения'],
  'O‘quvchi': ['Student', 'Ученик'], 'O‘qituvchi': ['Teacher', 'Преподаватель'], 'Administrator': ['Administrator', 'Администратор'],
  'ASOSIY': ['MAIN', 'ГЛАВНОЕ'], 'BOSHQARUV': ['MANAGEMENT', 'УПРАВЛЕНИЕ'],
  'O‘QUV JARAYONI': ['LEARNING', 'ОБУЧЕНИЕ'], 'XABARLAR': ['MESSAGES', 'СООБЩЕНИЯ'], 'SOZLAMALAR': ['SETTINGS', 'НАСТРОЙКИ'],
  'Kurslar': ['Courses', 'Курсы'], 'Mavzular va testlar': ['Topics and quizzes', 'Темы и тесты'],
  'Foydalanuvchi nomi': ['Username', 'Имя пользователя'], 'Parol': ['Password', 'Пароль'],
  'Tizimga kirish': ['Sign in', 'Войти'], 'Ro‘yxatdan o‘tish': ['Register', 'Регистрация'],
  'Parolni unutdingizmi?': ['Forgot password?', 'Забыли пароль?'], 'Hisob yaratish': ['Create account', 'Создать аккаунт'],
  'Ism': ['First name', 'Имя'], 'Familiya': ['Last name', 'Фамилия'], 'Email': ['Email', 'Эл. почта'],
  'Qidirish': ['Search', 'Поиск'], 'Tozalash': ['Clear', 'Очистить'], 'Yopish': ['Close', 'Закрыть'],
  'Topshiriq nomi': ['Assignment title', 'Название задания'], 'Maksimal ball': ['Maximum score', 'Максимальный балл'],
  'Topshirish muddati': ['Deadline', 'Срок сдачи'], 'Topshiriq tavsifi': ['Assignment description', 'Описание задания'],
  'Topshiriqni yaratish': ['Create assignment', 'Создать задание'], 'Javobingiz': ['Your answer', 'Ваш ответ'],
  'Javobni yuborish': ['Submit answer', 'Отправить ответ'], 'Vazifani topshirish': ['Submit assignment', 'Сдать задание'],
  'Javobni yangilash': ['Update answer', 'Обновить ответ'], 'Guruh nomi': ['Group name', 'Название группы'],
  'Guruh kodi': ['Group code', 'Код группы'], 'Guruh yaratish': ['Create group', 'Создать группу'],
  'Yangi guruh': ['New group', 'Новая группа'], 'Yangi topshiriq': ['New assignment', 'Новое задание'],
  'Yordam markazi': ['Help center', 'Помощь'], 'Tizimdan chiqish': ['Sign out', 'Выйти'],
  'Yuklanmoqda': ['Loading', 'Загрузка'], 'Profil': ['Profile', 'Профиль'],
  ...legacy,
  ...ui,
};
const languages = ['uz', 'en', 'ru'];
export function getLanguage() { return languages.includes(localStorage.getItem('edutrack-language')) ? localStorage.getItem('edutrack-language') : 'uz'; }
export function t(text) {
  const index = languages.indexOf(getLanguage()) - 1;
  const numbered = typeof text === 'string' && text.match(/^Javob (\d+)$/);
  if (index >= 0 && numbered) return translations.Javob[index] + ' ' + numbered[1];
  return index < 0 ? text : translations[text]?.[index] || text;
}
export function setLanguage(value) {
  if (languages.includes(value)) { localStorage.setItem('edutrack-language', value); window.location.reload(); }
}
export function initializeAppearance() {
  document.documentElement.lang = getLanguage();
  document.documentElement.dataset.theme = localStorage.getItem('edutrack-theme') || 'light';
}
export function toggleTheme() {
  const theme = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  document.documentElement.dataset.theme = theme;
  localStorage.setItem('edutrack-theme', theme);
  return theme;
}
