import unittest,time
from fastapi.testclient import TestClient
from backend.main import app
from tests.benchmark import make

class API(unittest.TestCase):
    def test_api(self):
        client = TestClient(app)
        self.assertEqual(client.post("/api/load?ext=wav",content=b"bad").status_code,403)
        client.headers.update({"X-TabForge":"1"})
        path,_,d = make("line")
        upload = client.post("/api/load?ext=wav",content=path.read_bytes())
        self.assertEqual(upload.status_code,200)
        query = "/api/run?track="+upload.headers["X-Track"]+"&start=0.9&end=2.4"
        jid = client.post(query,json={"algo":"ai"}).json()
        for _ in range(300):
            result = client.get("/api/job/"+jid).json()
            if "notes" in result or "error" in result:
                break
            time.sleep(.05)
        self.assertTrue(result.get("notes"),result)
        self.assertTrue(all(.9<=n["start"]<n["end"]<=2.4 for n in result["notes"]))
        jid = client.post(query,json={"algo":"ai"}).json()
        self.assertEqual(client.get("/api/job/"+jid).json()["progress"],100)
        jid = client.post(query,json={"algo":"auto","threshold":51}).json()
        self.assertTrue(client.delete("/api/job/"+jid).json())
        self.assertTrue(client.get("/api/job/"+jid).json()["cancel"])
