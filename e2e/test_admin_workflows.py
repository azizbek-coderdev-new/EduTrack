"""Opt-in Playwright smoke tests against a running EduTrack staging instance.

Environment:
  EDUTRACK_BASE_URL       e.g. http://127.0.0.1:8000
  EDUTRACK_ADMIN_USER     existing administrator login
  EDUTRACK_ADMIN_PASSWORD existing administrator password
  CHROMIUM_EXECUTABLE_PATH optional path to Chrome/Chromium

Install: py -3 -m pip install -r requirements-e2e.txt
         py -3 -m playwright install chromium
Run:     py -3 -m unittest discover -s e2e -v
"""
import os
import time
import unittest

from playwright.sync_api import sync_playwright

BASE_URL = os.getenv("EDUTRACK_BASE_URL", "").rstrip("/")
ADMIN_USER = os.getenv("EDUTRACK_ADMIN_USER", "")
ADMIN_PASSWORD = os.getenv("EDUTRACK_ADMIN_PASSWORD", "")
STUDENT_USER = os.getenv("EDUTRACK_STUDENT_USER", "")
STUDENT_PASSWORD = os.getenv("EDUTRACK_STUDENT_PASSWORD", "")
TEACHER_USER = os.getenv("EDUTRACK_TEACHER_USER", "")
TEACHER_PASSWORD = os.getenv("EDUTRACK_TEACHER_PASSWORD", "")
ENABLED = bool(BASE_URL and ADMIN_USER and ADMIN_PASSWORD)


@unittest.skipUnless(ENABLED, "Set EDUTRACK_BASE_URL and administrator credentials to run staging E2E")
class AdminBrowserSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.playwright = sync_playwright().start()
        launch = {"headless": True}
        executable = os.getenv("CHROMIUM_EXECUTABLE_PATH")
        if executable:
            launch["executable_path"] = executable
        cls.browser = cls.playwright.chromium.launch(**launch)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()

    def setUp(self):
        self.context = self.browser.new_context(viewport={"width": 1365, "height": 900})
        self.page = self.context.new_page()
        self.page.goto(BASE_URL, wait_until="networkidle")
        self.page.get_by_label("Foydalanuvchi nomi").fill(ADMIN_USER)
        self.page.get_by_label("Parol", exact=True).fill(ADMIN_PASSWORD)
        self.page.get_by_role("button", name="Tizimga kirish").click()
        self.page.get_by_role("navigation", name="Asosiy navigatsiya").wait_for()

    def tearDown(self):
        self.context.close()

    def test_group_create_search_and_archive(self):
        self.page.get_by_role("button", name="Guruhlar", exact=True).click()
        unique = f"E2E Group {int(time.time())}"
        code = f"E2E{int(time.time()) % 100000:05d}"
        self.page.get_by_label("Guruh nomi").fill(unique)
        self.page.get_by_label("Guruh kodi").fill(code)
        self.page.get_by_role("button", name="Guruh yaratish").click()
        self.page.get_by_role("search").get_by_role("textbox").fill(code)
        self.page.get_by_role("search").get_by_role("button", name="Qidirish").click()
        self.page.get_by_text(unique, exact=True).wait_for()
        self.page.once("dialog", lambda dialog: dialog.accept())
        self.page.get_by_role("button", name=f"{unique} guruhini arxivlash").click()
        self.page.get_by_text("Arxivlangan", exact=True).wait_for()

    def test_mobile_navigation_and_keyboard_skip_link(self):
        self.page.set_viewport_size({"width": 390, "height": 844})
        skip_link = self.page.get_by_role("link", name="Asosiy kontentga o‘tish")
        skip_link.focus()
        self.assertTrue(skip_link.is_visible())
        self.page.keyboard.press("Tab")
        menu = self.page.get_by_role("button", name="Menyuni ochish")
        menu.click()
        self.assertEqual(menu.get_attribute("aria-expanded"), "true")
        self.page.get_by_role("navigation", name="Asosiy navigatsiya").wait_for()

    def test_admin_operations_dashboard_loads(self):
        self.page.get_by_role("navigation", name="Asosiy navigatsiya").get_by_role("button", name="Tizim holati").click()
        self.page.get_by_role("heading", name="Tizim holati").wait_for()
        self.page.get_by_role("heading", name="Xizmatlar holati").wait_for()
        self.page.get_by_role("button", name="Yangilash").click()
        self.page.get_by_role("heading", name="Tizim holati").wait_for()


class RoleBoundaryBrowserSmokeTests(unittest.TestCase):
    """Optional browser check that non-admin roles cannot enter admin screens/APIs."""

    @classmethod
    def setUpClass(cls):
        has_role_credentials = (STUDENT_USER and STUDENT_PASSWORD) or (TEACHER_USER and TEACHER_PASSWORD)
        if not BASE_URL or not has_role_credentials:
            raise unittest.SkipTest("Set EDUTRACK_BASE_URL and at least one Student/Teacher credential pair to run role-boundary E2E")
        cls.playwright = sync_playwright().start()
        launch = {"headless": True}
        executable = os.getenv("CHROMIUM_EXECUTABLE_PATH")
        if executable:
            launch["executable_path"] = executable
        cls.browser = cls.playwright.chromium.launch(**launch)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()

    def assert_role_is_denied_admin_api(self, username, password):
        context = self.browser.new_context(viewport={"width": 1365, "height": 900})
        try:
            page = context.new_page()
            page.goto(BASE_URL, wait_until="networkidle")
            page.get_by_label("Foydalanuvchi nomi").fill(username)
            page.get_by_label("Parol", exact=True).fill(password)
            page.get_by_role("button", name="Tizimga kirish").click()
            navigation = page.get_by_role("navigation", name="Asosiy navigatsiya")
            navigation.wait_for()
            self.assertEqual(navigation.get_by_role("button", name="Tizim holati").count(), 0)
            status = page.evaluate("""async () => {
                const response = await fetch('/api/v1/admin/groups/', { credentials: 'same-origin' });
                return response.status;
            }""")
            self.assertEqual(status, 403)
        finally:
            context.close()

    @unittest.skipUnless(STUDENT_USER and STUDENT_PASSWORD, "Set EDUTRACK_STUDENT_USER/PASSWORD for student E2E")
    def test_student_is_denied_admin_navigation_and_api(self):
        self.assert_role_is_denied_admin_api(STUDENT_USER, STUDENT_PASSWORD)

    @unittest.skipUnless(TEACHER_USER and TEACHER_PASSWORD, "Set EDUTRACK_TEACHER_USER/PASSWORD for teacher E2E")
    def test_teacher_is_denied_admin_navigation_and_api(self):
        self.assert_role_is_denied_admin_api(TEACHER_USER, TEACHER_PASSWORD)


if __name__ == "__main__":
    unittest.main()
