import io
import unittest

import app as supplyguard_app


class UploadCsvTests(unittest.TestCase):
    def setUp(self):
        self.client = supplyguard_app.app.test_client()

    def upload(self, contents, filename="inventory.csv"):
        return self.client.post(
            "/api/upload-csv",
            data={"file": (io.BytesIO(contents.encode("utf-8")), filename)},
            content_type="multipart/form-data",
        )

    def test_valid_csv_returns_store_analysis_and_model_warning(self):
        response = self.upload(
            "medicine,category,stock_level,unit_price,expiry_days_remaining,batch_no\n"
            "Azithromycin,Antibiotic,150,85.50,45,BATCH-01\n"
        )

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["metadata"]["source"], "uploaded_csv")
        self.assertEqual(payload["kpis"]["total_items_checked"], 1)
        self.assertEqual(payload["items"][0]["medicine"], "Azithromycin")
        self.assertEqual(payload["items"][0]["batch_no"], "BATCH-01")
        self.assertTrue(payload["metadata"]["warnings"])

    def test_missing_columns_returns_actionable_error(self):
        response = self.upload("medicine,stock_level\nAspirin,10\n")

        self.assertEqual(response.status_code, 400)
        self.assertIn("unit_price", response.get_json()["error"])

    def test_negative_stock_is_rejected(self):
        response = self.upload(
            "medicine,stock_level,unit_price,expiry_days_remaining\n"
            "Azithromycin,-1,85,45\n"
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("cannot be negative", response.get_json()["error"])

    def test_non_csv_file_is_rejected(self):
        response = self.upload("not a csv", filename="inventory.txt")

        self.assertEqual(response.status_code, 400)
        self.assertIn(".csv", response.get_json()["error"])

    def test_empty_medicine_name_is_rejected(self):
        response = self.upload(
            "medicine,stock_level,unit_price,expiry_days_remaining\n"
            ",10,85,45\n"
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("Medicine name is required", response.get_json()["error"])


if __name__ == "__main__":
    unittest.main()
