"""Opt-in browser checks for the learning UI on a QA instance."""
import os
import unittest
from playwright.sync_api import sync_playwright

URL = os.getenv("EDUTRACK_BASE_URL", "").rstrip("/")
USER = os.getenv("EDUTRACK_STUDENT_USER", "")
PASSWORD = os.getenv("EDUTRACK_STUDENT_PASSWORD", "")


@unittest.skipUnless(URL and USER and PASSWORD, "Set QA URL and student credentials")
class LearningBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.playwright = sync_playwright().start()
        options = {"headless": True}
        if os.getenv("CHROMIUM_EXECUTABLE_PATH"):
            options["executable_path"] = os.environ["CHROMIUM_EXECUTABLE_PATH"]
        cls.browser = cls.playwright.chromium.launch(**options)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()

    def setUp(self):
        self.context = self.browser.new_context()
        self.page = self.context.new_page()
        self.page.goto(URL, wait_until="networkidle")
        self.page.get_by_label("Foydalanuvchi nomi").fill(USER)
        self.page.get_by_label("Parol", exact=True).fill(PASSWORD)
        self.page.get_by_role("button", name="Tizimga kirish").click()
        self.page.get_by_role("navigation", name="Asosiy navigatsiya").wait_for()

    def tearDown(self):
        self.context.close()

    def test_learning_navigation(self):
        nav = self.page.get_by_role("navigation", name="Asosiy navigatsiya")
        for label in ["Mavzular va testlar", "Kalendar", "Rivojlanish", "Bildirishnoma sozlamalari"]:
            nav.get_by_role("button", name=label).click()
            self.page.get_by_role("heading", name={
                "Mavzular va testlar": "Kurs mavzulari va testlar",
            }.get(label, label), exact=True).wait_for()

    def test_appearance_persists(self):
        self.page.get_by_role("button", name="Dark theme").click()
        self.page.reload(wait_until="networkidle")
        self.assertEqual(self.page.locator("html").get_attribute("data-theme"), "dark")
        self.page.get_by_label("Language").select_option("en")
        self.page.wait_for_function("document.documentElement.lang === 'en'")
        self.page.get_by_role("button", name="Topics and quizzes").wait_for()
