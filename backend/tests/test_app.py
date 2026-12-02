import os
import tempfile
import unittest

import app as business_app


class BusinessPlanApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        business_app.DATABASE = os.path.join(self.temp.name, "test.db")
        business_app.initialize_database()
        self.client = business_app.app.test_client()
        self.client.post("/api/auth/register", json={"name": "Test User", "email": "test@example.com", "password": "password123"})

    def tearDown(self):
        self.temp.cleanup()

    def sample(self):
        return {"business_name": "Northstar Studio", "category": "Creative Services", "description": "A small design studio for local makers.", "products": "Brand identity and websites", "customers": "Independent retailers", "location": "Portland", "business_model": "B2B", "goals": "Reach 20 clients", "employees": 2, "investment": 25000, "monthly_sales": 12000, "monthly_expenses": 7000}

    def test_registration_login_and_persisted_plan_crud(self):
        self.assertEqual(self.client.get("/api/auth/me").json["user"]["email"], "test@example.com")
        response = self.client.post("/api/plans", json=self.sample())
        self.assertEqual(response.status_code, 201)
        plan = response.json["plan"]
        self.assertEqual(plan["generation_source"], "template")
        self.assertEqual(len(plan["content"]), 16)
        self.assertEqual(plan["financials"]["monthly_profit"], 5000)
        self.assertEqual(self.client.get("/api/plans").json["plans"][0]["id"], plan["id"])
        self.assertEqual(self.client.put(f"/api/plans/{plan['id']}", json={"inputs": self.sample(), "content": plan["content"]}).status_code, 200)
        self.assertEqual(self.client.delete(f"/api/plans/{plan['id']}").status_code, 200)

    def test_pdf_download_and_input_validation(self):
        plan = self.client.post("/api/plans", json=self.sample()).json["plan"]
        pdf = self.client.get(f"/api/plans/{plan['id']}/pdf")
        self.assertEqual(pdf.status_code, 200)
        self.assertEqual(pdf.mimetype, "application/pdf")
        invalid = self.sample()
        invalid["investment"] = -1
        self.assertEqual(self.client.post("/api/plans", json=invalid).status_code, 400)

    def test_plans_require_authentication(self):
        self.client.post("/api/auth/logout")
        self.assertEqual(self.client.get("/api/plans").status_code, 401)


if __name__ == "__main__":
    unittest.main()