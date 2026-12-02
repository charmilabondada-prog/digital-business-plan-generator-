import os
import tempfile
import unittest

try:
    from backend import app as business_app
except ModuleNotFoundError:
    import app as business_app


class BusinessPlanApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.original_db_path = business_app.DB_PATH
        business_app.DB_PATH = os.path.join(self.temp.name, "test.sqlite3")
        business_app.init_db()
        self.client = business_app.app.test_client()
        response = self.client.post("/api/auth/register", json={"name": "Test User", "email": "test@example.com", "password": "password123"})
        self.assertEqual(response.status_code, 201)

    def tearDown(self):
        business_app.DB_PATH = self.original_db_path
        self.temp.cleanup()

    def sample(self):
        return {"idea": "A neighborhood studio for independent makers", "industry": "Creative Services", "audience": "Independent retailers", "location": "Portland", "goal": "Reach 20 clients", "budget": 25000}

    def test_registration_login_and_persisted_plan_crud(self):
        self.assertEqual(self.client.get("/api/auth/me").json["user"]["email"], "test@example.com")
        self.client.post("/api/auth/logout")
        login = self.client.post("/api/auth/login", json={"email": "test@example.com", "password": "password123"})
        self.assertEqual(login.status_code, 200)

        response = self.client.post("/api/plans/generate", json=self.sample())
        self.assertEqual(response.status_code, 201)
        plan = response.json["plan"]
        self.assertEqual(self.client.get("/api/plans").json["plans"][0]["id"], plan["id"])
        updated = self.client.put(f"/api/plans/{plan['id']}", json={"title": "Updated Studio Plan"})
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json["plan"]["title"], "Updated Studio Plan")
        self.assertEqual(self.client.delete(f"/api/plans/{plan['id']}").status_code, 200)
        self.assertEqual(self.client.get(f"/api/plans/{plan['id']}").status_code, 404)

    def test_pdf_download_and_input_validation(self):
        plan = self.client.post("/api/plans/generate", json=self.sample()).json["plan"]
        pdf = self.client.get(f"/api/plans/{plan['id']}/pdf")
        self.assertEqual(pdf.status_code, 200)
        self.assertEqual(pdf.mimetype, "application/pdf")
        invalid = self.client.post("/api/plans/generate", json={"idea": "short"})
        self.assertEqual(invalid.status_code, 400)

    def test_plans_require_authentication(self):
        self.client.post("/api/auth/logout")
        self.assertEqual(self.client.get("/api/plans").status_code, 401)

    def test_cross_origin_configuration_and_local_session_cookie(self):
        self.assertTrue(business_app.app.config["SESSION_COOKIE_HTTPONLY"])
        self.assertEqual(business_app.app.config["SESSION_COOKIE_SAMESITE"], "Lax")
        response = self.client.get("/api/health", headers={"Origin": "http://localhost:5173"})
        self.assertEqual(response.headers.get("Access-Control-Allow-Origin"), "http://localhost:5173")
        self.assertEqual(response.headers.get("Access-Control-Allow-Credentials"), "true")


if __name__ == "__main__":
    unittest.main()
